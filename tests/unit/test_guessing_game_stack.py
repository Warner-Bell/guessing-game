import aws_cdk as core
import aws_cdk.assertions as assertions

from guessing_game.guessing_game_stack import (
    GuessingGameStack,
)


def _template():
    app = core.App()
    stack = GuessingGameStack(app, "GuessingGameStack")
    return assertions.Template.from_stack(stack)


def test_dynamodb_table_is_pay_per_request():
    template = _template()
    template.has_resource_properties(
        "AWS::DynamoDB::Table",
        {
            "BillingMode": "PAY_PER_REQUEST",
            "KeySchema": [{"AttributeName": "gameId", "KeyType": "HASH"}],
        },
    )


def test_lambda_runtime_and_handler():
    template = _template()
    template.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Runtime": "python3.12",
            "Handler": "handler.handler",
        },
    )


def test_http_api_created():
    template = _template()
    template.resource_count_is("AWS::ApiGatewayV2::Api", 1)


def test_three_routes_defined():
    template = _template()
    template.resource_count_is("AWS::ApiGatewayV2::Route", 3)


def test_lambda_has_table_env_var():
    template = _template()
    template.has_resource_properties(
        "AWS::Lambda::Function",
        {
            "Environment": {
                "Variables": {"TABLE_NAME": assertions.Match.any_value()}
            }
        },
    )
