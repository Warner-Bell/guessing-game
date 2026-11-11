import json
import os
import random
import uuid

import boto3

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(os.environ["TABLE_NAME"])


def _response(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def handler(event, context):
    method = event["requestContext"]["http"]["method"]
    path = event["requestContext"]["http"]["path"]

    # POST /games  -> start a new game
    if method == "POST" and path == "/games":
        game_id = str(uuid.uuid4())
        secret = random.randint(1, 100)
        table.put_item(
            Item={"gameId": game_id, "secret": secret, "guesses": 0, "solved": False}
        )
        return _response(
            201, {"gameId": game_id, "message": "Guess a number between 1 and 100."}
        )

    # POST /games/{id}/guess  -> make a guess
    if method == "POST" and path.startswith("/games/") and path.endswith("/guess"):
        game_id = event["pathParameters"]["id"]
        item = table.get_item(Key={"gameId": game_id}).get("Item")
        if not item:
            return _response(404, {"error": "game not found"})
        if item["solved"]:
            return _response(400, {"error": "game already solved"})
        try:
            guess = int(json.loads(event["body"])["guess"])
        except (KeyError, ValueError, TypeError):
            return _response(400, {"error": 'body must be JSON like {"guess": 42}'})

        secret = int(item["secret"])
        guesses = int(item["guesses"]) + 1

        if guess == secret:
            table.update_item(
                Key={"gameId": game_id},
                UpdateExpression="SET guesses = :g, solved = :s",
                ExpressionAttributeValues={":g": guesses, ":s": True},
            )
            return _response(200, {"result": "correct", "guesses": guesses})

        table.update_item(
            Key={"gameId": game_id},
            UpdateExpression="SET guesses = :g",
            ExpressionAttributeValues={":g": guesses},
        )
        hint = "higher" if guess < secret else "lower"
        return _response(200, {"result": hint, "guesses": guesses})

    # GET /games/{id}  -> current game state
    if method == "GET" and path.startswith("/games/"):
        game_id = event["pathParameters"]["id"]
        item = table.get_item(Key={"gameId": game_id}).get("Item")
        if not item:
            return _response(404, {"error": "game not found"})
        return _response(
            200,
            {
                "gameId": game_id,
                "guesses": int(item["guesses"]),
                "solved": item["solved"],
            },
        )

    return _response(404, {"error": "no such route"})
