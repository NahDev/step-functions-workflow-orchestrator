import logging
import re

logger = logging.getLogger()
logger.setLevel(logging.INFO)

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DOCUMENT_PATTERN = re.compile(r"^\d{11}$")
REQUIRED_FIELDS = ("registration_id", "full_name", "email", "document_number")


class ValidationError(Exception):
    pass


def start(event: dict) -> dict:
    logger.info("Validating registration payload for %s", event.get("registration_id"))

    missing_fields = [field for field in REQUIRED_FIELDS if not event.get(field)]
    if missing_fields:
        raise ValidationError(f"Missing required fields: {', '.join(missing_fields)}")

    email = str(event["email"]).strip().lower()
    document_number = re.sub(r"\D", "", str(event["document_number"]))
    full_name = str(event["full_name"]).strip()

    if len(full_name) < 3:
        raise ValidationError("full_name must have at least 3 characters")
    if not EMAIL_PATTERN.match(email):
        raise ValidationError("email format is invalid")
    if not DOCUMENT_PATTERN.match(document_number):
        raise ValidationError("document_number must contain exactly 11 digits")

    validated_payload = {
        **event,
        "email": email,
        "document_number": document_number,
        "full_name": full_name,
        "validation_status": "PASSED",
    }
    logger.info("Validation passed for %s", validated_payload["registration_id"])
    return validated_payload


def handler(event, context):
    return start(event)
