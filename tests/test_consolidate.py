from consolidate.app import _decision


def test_decision_approved_for_low_risk():
    assert _decision({"risk_level": "LOW"}) == "APPROVED"


def test_decision_manual_review_for_medium_risk():
    assert _decision({"risk_level": "MEDIUM"}) == "MANUAL_REVIEW"


def test_decision_rejected_for_high_risk():
    assert _decision({"risk_level": "HIGH"}) == "REJECTED"
