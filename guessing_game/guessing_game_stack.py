from aws_cdk import (
    Stack,
    RemovalPolicy,
    Duration,
    CfnOutput,
    aws_dynamodb as dynamodb,
    aws_lambda as lambda_,
    aws_apigatewayv2 as apigwv2,
    aws_apigatewayv2_integrations as apigw_integrations,
)
from constructs import Construct


class GuessingGameStack(Stack):

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        games_table = dynamodb.Table(
            self, "GamesTable",
            partition_key=dynamodb.Attribute(
                name="gameId",
                type=dynamodb.AttributeType.STRING,
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY,
        )

        game_fn = lambda_.Function(
            self, "GameFunction",
            runtime=lambda_.Runtime.PYTHON_3_12,
            handler="handler.handler",
            code=lambda_.Code.from_asset("lambda"),
            timeout=Duration.seconds(10),
            environment={
                "TABLE_NAME": games_table.table_name,
            },
        )

        games_table.grant_read_write_data(game_fn)

        # HTTP API (API Gateway v2) as the front door
        http_api = apigwv2.HttpApi(self, "GameApi")

        game_integration = apigw_integrations.HttpLambdaIntegration(
            "GameIntegration", game_fn
        )

        http_api.add_routes(
            path="/games",
            methods=[apigwv2.HttpMethod.POST],
            integration=game_integration,
        )
        http_api.add_routes(
            path="/games/{id}",
            methods=[apigwv2.HttpMethod.GET],
            integration=game_integration,
        )
        http_api.add_routes(
            path="/games/{id}/guess",
            methods=[apigwv2.HttpMethod.POST],
            integration=game_integration,
        )

        CfnOutput(self, "ApiUrl", value=http_api.api_endpoint)