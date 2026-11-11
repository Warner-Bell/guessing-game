#!/usr/bin/env bash
# Destroy everything scripts/deploy.sh creates, then sweep for leftovers.
#   1. cdk destroy GuessingGameStack (table, Lambda, HTTP API, IAM role)
#   2. delete the Lambda log group, which outlives the stack
#   3. with --with-ci: also delete the CodeBuild runner project named guessing-game (created by
#      hand per the README, not by deploy.sh), its webhook, its log group, and its service role
#      when the role name contains "guessing-game"
#   4. sweep: stack, log groups and (with --with-ci) the project must all be gone; exit 1 if not
#
# Without --yes it only lists what exists and deletes nothing.
#
# Usage: scripts/destroy.sh [--with-ci] --yes
set -euo pipefail
cd "$(dirname "$0")/.."
REGION=us-east-1
STACK=GuessingGameStack
PROJECT=guessing-game
WITH_CI=0; YES=0
for a in "$@"; do case "$a" in --with-ci) WITH_CI=1 ;; --yes) YES=1 ;; *) echo "unknown option $a"; exit 2 ;; esac; done
if [ $YES = 0 ]; then
  echo "PLAN (nothing deleted; re-run with --yes):"
  aws cloudformation describe-stacks --region $REGION --stack-name $STACK --query 'Stacks[0].[StackName,StackStatus]' --output text 2>/dev/null || echo "  stack $STACK: not found"
  aws logs describe-log-groups --region $REGION --log-group-name-prefix "/aws/lambda/$STACK" --query 'logGroups[].logGroupName' --output text
  [ $WITH_CI = 1 ] && aws codebuild batch-get-projects --region $REGION --names $PROJECT --query 'projects[].name' --output text
  exit 0
fi

FN=""
if aws cloudformation describe-stacks --region $REGION --stack-name $STACK >/dev/null 2>&1; then
  FN=$(aws cloudformation describe-stack-resources --region $REGION --stack-name $STACK \
        --query "StackResources[?ResourceType=='AWS::Lambda::Function'].PhysicalResourceId" --output text)
  [ -d node_modules ] || npm ci --no-audit --no-fund
  APP=".venv/bin/python app.py"; [ -x .venv/bin/python ] || APP="python3 app.py"
  npx cdk destroy --app "$APP" --force $STACK
else
  echo "stack $STACK: not found"
fi

for g in $(aws logs describe-log-groups --region $REGION --log-group-name-prefix "/aws/lambda/$STACK" \
             --query 'logGroups[].logGroupName' --output text) ${FN:+/aws/lambda/$FN}; do
  aws logs delete-log-group --region $REGION --log-group-name "$g" 2>/dev/null && echo "log group deleted: $g" || true
done

if [ $WITH_CI = 1 ]; then
  if aws codebuild batch-get-projects --region $REGION --names $PROJECT --query 'projects[0].name' --output text | grep -qx $PROJECT; then
    ROLE=$(aws codebuild batch-get-projects --region $REGION --names $PROJECT --query 'projects[0].serviceRole' --output text | awk -F/ '{print $NF}')
    aws codebuild delete-webhook --region $REGION --project-name $PROJECT 2>/dev/null || true
    aws codebuild delete-project --region $REGION --name $PROJECT && echo "codebuild project deleted: $PROJECT"
    aws logs delete-log-group --region $REGION --log-group-name /aws/codebuild/$PROJECT 2>/dev/null || true
    if [[ "$ROLE" == *guessing-game* ]]; then
      for p in $(aws iam list-role-policies --role-name "$ROLE" --query PolicyNames --output text); do aws iam delete-role-policy --role-name "$ROLE" --policy-name "$p"; done
      for a in $(aws iam list-attached-role-policies --role-name "$ROLE" --query 'AttachedPolicies[].PolicyArn' --output text); do aws iam detach-role-policy --role-name "$ROLE" --policy-arn "$a"; done
      aws iam delete-role --role-name "$ROLE" && echo "role deleted: $ROLE"
    else
      echo "NOTE: CodeBuild service role '$ROLE' does not contain 'guessing-game'; left in place, delete it yourself if nothing else uses it"
    fi
  else
    echo "codebuild project $PROJECT: not found"
  fi
fi

# Sweep
LEFT=0
aws cloudformation describe-stacks --region $REGION --stack-name $STACK >/dev/null 2>&1 && { echo "LEFT: stack $STACK"; LEFT=1; }
for g in $(aws logs describe-log-groups --region $REGION --log-group-name-prefix "/aws/lambda/$STACK" --query 'logGroups[].logGroupName' --output text); do echo "LEFT: log group $g"; LEFT=1; done
if [ $WITH_CI = 1 ]; then
  aws codebuild batch-get-projects --region $REGION --names $PROJECT --query 'projects[0].name' --output text | grep -qx $PROJECT && { echo "LEFT: codebuild project $PROJECT"; LEFT=1; }
fi
[ $LEFT = 0 ] && echo "SWEEP: 0 left" || echo "SWEEP: resources left (see above)"
exit $LEFT
