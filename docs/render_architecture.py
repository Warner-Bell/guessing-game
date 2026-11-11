#!/usr/bin/env python3
"""Render the guessing-game architecture diagram (docs/architecture.png).

Requires the `diagrams` package and Graphviz (`dot` on PATH):
    pip install diagrams
    python3 docs/render_architecture.py

The node set is grounded entirely in this repo's own source:
  - Data plane: guessing_game/guessing_game_stack.py
    (API Gateway HTTP API v2 with 3 routes, one Python 3.12 Lambda, a
    PAY_PER_REQUEST DynamoDB table keyed on gameId, and the
    table.grant_read_write_data(fn) IAM grant) and lambda/handler.py.
  - Control plane: .github/workflows/deploy.yml (a push to main fires a
    workflow_job webhook that CodeBuild receives as an ephemeral GitHub
    Actions runner; the job runs cdk deploy, which assumes the CDK
    bootstrap roles cdk-hnb659fds-* to drive CloudFormation).

GitHub uses the diagrams onprem VCS glyph (an accurate GitHub mark). The
table.grant_read_write_data(fn) IAM grant is drawn as the labelled edge
between the Lambda and the table rather than as a separate node, since IAM
scopes that access path rather than sitting in the request flow.
Edge semantics are stated in the README caption: solid blue is the request
path, solid green is the IAM-granted data access, and dashed grey is the
CI/CD provisioning path that runs only on a push to main.
"""
import os

from diagrams import Cluster, Diagram, Edge
from diagrams.aws.compute import Lambda
from diagrams.aws.database import Dynamodb
from diagrams.aws.devtools import Codebuild
from diagrams.aws.general import Users
from diagrams.aws.management import Cloudformation
from diagrams.aws.network import APIGateway
from diagrams.onprem.vcs import Github

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "architecture")  # diagrams appends .png

GRAPH = {
    "fontsize": "24",
    "fontname": "Helvetica-Bold",
    "bgcolor": "white",
    "pad": "0.5",
    "nodesep": "0.7",
    "ranksep": "1.1",
    "splines": "spline",
    "newrank": "true",
}
NODE = {"fontsize": "12", "fontname": "Helvetica"}
EDGE = {"fontsize": "11", "fontname": "Helvetica", "fontcolor": "#333333"}

REQUEST = dict(color="#0b5fff", fontcolor="#0b5fff", penwidth="1.6")
GRANT = dict(color="#1a7f37", fontcolor="#1a7f37", penwidth="1.6")
DEPLOY = dict(style="dashed", color="#888888", fontcolor="#666666")

with Diagram(
    "Serverless Guessing Game",
    filename=OUT,
    outformat="png",
    show=False,
    direction="LR",
    graph_attr=GRAPH,
    node_attr=NODE,
    edge_attr=EDGE,
):
    player = Users("Player\ncurl / HTTP client")

    with Cluster("CI/CD (control plane): CodeBuild as a GitHub Actions runner"):
        gh = Github("GitHub\npush to main")
        cb = Codebuild("CodeBuild\nephemeral self-hosted runner")
        cfn = Cloudformation("CloudFormation\nGuessingGameStack")

        gh >> Edge(label="workflow_job webhook\n(WORKFLOW_JOB_QUEUED)", **DEPLOY) >> cb
        cb >> Edge(label="cdk deploy\nassumes cdk-hnb659fds-* roles", **DEPLOY) >> cfn

    with Cluster("Runtime (data plane)"):
        api = APIGateway("API Gateway\nHTTP API v2\n3 routes")
        fn = Lambda("GameFunction\nPython 3.12\nhandler.handler")
        table = Dynamodb("GamesTable\nPAY_PER_REQUEST\nPK: gameId")

        api >> Edge(label="Lambda proxy\nintegration", **REQUEST) >> fn
        fn >> Edge(label="grant_read_write_data\n(least privilege)", **GRANT) >> table

    player >> Edge(label="HTTPS", **REQUEST) >> api
    cfn >> Edge(label="provisions", **DEPLOY) >> api

print(OUT + ".png")
