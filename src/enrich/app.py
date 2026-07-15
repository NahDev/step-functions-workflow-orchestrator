import json
import logging
import os
import urllib.error
import urllib.request

logger = logging.getLogger()
logger.setLevel(logging.INFO)


class ExternalApiError(Exception):
    pass


def start(event: dict) -> dict:
    mock_api_url = os.environ["MOCK_API_URL"]
    request_timeout_seconds = int(os.environ.get("REQUEST_TIMEOUT_SECONDS", "5"))
    registration_id = event["registration_id"]
    document_number = event["document_number"]
    request_url = f"{mock_api_url}?document_number={document_number}"

    logger.info(
        "Calling external credit bureau API",
        extra={"registration_id": registration_id, "url": mock_api_url},
    )

    try:
        with urllib.request.urlopen(request_url, timeout=request_timeout_seconds) as response:
            enrichment = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8")
        logger.error("External API HTTP error %s: %s", error.code, body)
        raise ExternalApiError(f"HTTP {error.code}: external API failed") from error
    except urllib.error.URLError as error:
        logger.error("External API network error: %s", error.reason)
        raise ExternalApiError(f"Network error: {error.reason}") from error

    result = {
        **event,
        "enrichment": enrichment,
        "enrichment_status": "SUCCESS",
    }
    logger.info("Enrichment completed", extra={"registration_id": registration_id})
    return result


def handler(event, context):
    return start(event)
