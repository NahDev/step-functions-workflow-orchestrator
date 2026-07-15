import json
import logging
import os
from datetime import datetime, timezone

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)


def start(event: dict) -> dict:
    output_bucket_name = os.environ["OUTPUT_BUCKET_NAME"]
    registration_id = event["registration_id"]
    processed_at = datetime.now(timezone.utc)
    object_key = (
        f"registrations/year={processed_at:%Y}/month={processed_at:%m}/day={processed_at:%d}/"
        f"{registration_id}.json"
    )

    report = {
        "registration_id": registration_id,
        "full_name": event["full_name"],
        "email": event["email"],
        "document_number": event["document_number"],
        "validation_status": event.get("validation_status", "PASSED"),
        "enrichment_status": event.get("enrichment_status", "SUCCESS"),
        "enrichment": event.get("enrichment", {}),
        "decision": _decision(event.get("enrichment", {})),
        "processed_at": processed_at.isoformat(),
        "workflow": "registration-validation",
    }

    boto3.client("s3").put_object(
        Bucket=output_bucket_name,
        Key=object_key,
        Body=json.dumps(report, indent=2).encode("utf-8"),
        ContentType="application/json",
    )

    logger.info(
        "Report stored in S3",
        extra={"registration_id": registration_id, "object_key": object_key},
    )

    return {
        "registration_id": registration_id,
        "decision": report["decision"],
        "output_bucket": output_bucket_name,
        "output_key": object_key,
        "processed_at": report["processed_at"],
    }


def _decision(enrichment: dict) -> str:
    risk_level = enrichment.get("risk_level", "HIGH")
    if risk_level == "LOW":
        return "APPROVED"
    if risk_level == "MEDIUM":
        return "MANUAL_REVIEW"
    return "REJECTED"


def handler(event, context):
    return start(event)
