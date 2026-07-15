import pytest

from validate.app import ValidationError, start


def test_validate_accepts_clean_payload():
    result = start(
        {
            "registration_id": "reg-1",
            "full_name": " Ana Silva ",
            "email": "Ana.Silva@Example.com",
            "document_number": "529.982.247-25",
        }
    )

    assert result["email"] == "ana.silva@example.com"
    assert result["document_number"] == "52998224725"
    assert result["validation_status"] == "PASSED"


def test_validate_rejects_invalid_email():
    with pytest.raises(ValidationError, match="email"):
        start(
            {
                "registration_id": "reg-2",
                "full_name": "Ana Silva",
                "email": "invalid",
                "document_number": "52998224725",
            }
        )


def test_validate_rejects_missing_fields():
    with pytest.raises(ValidationError, match="Missing required fields"):
        start({"registration_id": "reg-3"})
