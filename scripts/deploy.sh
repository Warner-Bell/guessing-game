#!/usr/bin/env bash
# Deploy the guessing game: GuessingGameStack (DynamoDB table, Lambda, HTTP API) in us-east-1.
# Paired with scripts/destroy.sh, which removes everything this creates.
#
# Prerequisites: AWS credentials, Python 3.11+, Node 22, and a CDK-bootstrapped account in
# us-east-1 (npx cdk bootstrap). Run from anywhere; the script changes to the repo root.
#
# Usage: scripts/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."

[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt -r requirements-dev.txt
npm ci --no-audit --no-fund
.venv/bin/python -m pytest -q

# Pin the venv interpreter so npx cannot pick a system python3 without aws_cdk.
APP=".venv/bin/python app.py"
npx cdk synth --app "$APP" >/dev/null
npx cdk deploy --app "$APP" --require-approval never --outputs-file cdk-outputs.json

echo
echo "API: $(python3 -c "import json;print(json.load(open('cdk-outputs.json'))['GuessingGameStack']['ApiUrl'])")"
echo "Remove everything with: scripts/destroy.sh"
