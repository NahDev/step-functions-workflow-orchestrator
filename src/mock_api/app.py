import logging
import os
import random
import time
from datetime import datetime, timezone

logger = logging.getLogger()
logger.setLevel(logging.INFO)

def start(event: dict) -> dict:
    failure_rate = float(os.environ.get("MOCK_API_FAILURE_RATE", "0.5"))
    document_number = event.get("document_number") or event.get("queryStringParameters", {}).get("document_number")
    if not document_number:
        return _response(400, {"error": "document_number is required"})

    if random.random() < failure_rate:
        logger.warning("Simulated external API failure for document %s", document_number)
        return _response(
            503,
            {
                "error": "ExternalApiUnavailable",
                "message": "Upstream bureau temporarily unavailable",
                "retryable": True,
            },
        )

    score = 300 + (sum(int(digit) for digit in str(document_number) if digit.isdigit()) % 550)
    payload = {
        "document_number": document_number,
        "credit_score": score,
        "risk_level": _risk_level(score),
        "bureau_reference": f"BUR-{document_number[-4:]}-{int(time.time())}",
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "provider": "mock-credit-bureau",
    }
    logger.info("External API success for document %s", document_number)
    return _response(200, payload)


def _risk_level(score: int) -> str:
    if score >= 700:
        return "LOW"
    if score >= 500:
        return "MEDIUM"
    return "HIGH"


def _response(status_code: int, body: dict) -> dict:
    import json

    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def handler(event, context):
    return start(event)
