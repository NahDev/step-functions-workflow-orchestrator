import json
import logging
import os
import uuid

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def start(payload: dict) -> dict:
    state_machine_arn = os.environ["STATE_MACHINE_ARN"]
    if "registration_id" not in payload:
        payload["registration_id"] = str(uuid.uuid4())

    execution_name = f"reg-{payload['registration_id']}-{uuid.uuid4().hex[:8]}"[:80]
    response = boto3.client("stepfunctions").start_execution(
        stateMachineArn=state_machine_arn,
        name=execution_name,
        input=json.dumps(payload),
    )

    logger.info(
        "Started workflow execution %s for registration %s",
        response["executionArn"],
        payload["registration_id"],
    )

    return {
        "registration_id": payload["registration_id"],
        "execution_arn": response["executionArn"],
        "start_date": response["startDate"].isoformat(),
    }


def handler(event, context):
    try:
        body = event.get("body") or "{}"
        payload = json.loads(body) if isinstance(body, str) else body
        result = start(payload)
        return {
            "statusCode": 202,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps(result),
        }
    except Exception as error:
        logger.exception("Failed to start workflow execution")
        return {
            "statusCode": 500,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": str(error)}),
        }
