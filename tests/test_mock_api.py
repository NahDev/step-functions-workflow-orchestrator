import json

from mock_api.app import start


def test_mock_api_requires_document_number():
    response = start({})
    assert response["statusCode"] == 400


def test_mock_api_can_succeed_with_zero_failure_rate(monkeypatch):
    monkeypatch.setenv("MOCK_API_FAILURE_RATE", "0")
    response = start({"document_number": "52998224725"})

    assert response["statusCode"] == 200
    body = json.loads(response["body"])
    assert body["provider"] == "mock-credit-bureau"
    assert "credit_score" in body


def test_mock_api_can_fail_with_full_failure_rate(monkeypatch):
    monkeypatch.setenv("MOCK_API_FAILURE_RATE", "1")
    response = start({"document_number": "52998224725"})

    assert response["statusCode"] == 503
    body = json.loads(response["body"])
    assert body["retryable"] is True
