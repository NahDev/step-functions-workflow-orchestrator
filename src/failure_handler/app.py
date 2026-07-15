import json
import logging
import os
from datetime import datetime, timezone

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def start(event: dict) -> dict:
    output_bucket_name = os.environ["OUTPUT_BUCKET_NAME"]
    registration_id = event.get("registration_id", "unknown")
    processed_at = datetime.now(timezone.utc)
    object_key = (
        f"failures/year={processed_at:%Y}/month={processed_at:%m}/day={processed_at:%d}/"
        f"{registration_id}.json"
    )

    failure_report = {
        "registration_id": registration_id,
        "error": event.get("error", {}),
        "original_input": {
            "full_name": event.get("full_name"),
            "email": event.get("email"),
            "document_number": event.get("document_number"),
        },
        "failed_at": processed_at.isoformat(),
        "status": "FAILED_AFTER_RETRIES",
    }

    boto3.client("s3").put_object(
        Bucket=output_bucket_name,
        Key=object_key,
        Body=json.dumps(failure_report, indent=2).encode("utf-8"),
        ContentType="application/json",
    )

    logger.error(
        "Workflow failed after retries; failure report stored",
        extra={"registration_id": registration_id, "object_key": object_key},
    )

    return {
        "registration_id": registration_id,
        "status": "FAILED_AFTER_RETRIES",
        "output_bucket": output_bucket_name,
        "output_key": object_key,
        "failed_at": failure_report["failed_at"],
    }


def handler(event, context):
    return start(event)
