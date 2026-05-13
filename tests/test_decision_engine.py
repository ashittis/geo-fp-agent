"""Tests for N-09 Decision Engine."""

import config
from modules.decision_engine import make_decision


def _make(prob, **kwargs):
    return make_decision(
        alert_id="TEST-001",
        geo_match_probability=prob,
        feature_vector=[0] * 11,
        **kwargs,
    )


def test_suppress_below_threshold():
    """Probability < 0.30 should suppress."""
    d = _make(0.29)
    assert d.signal == "GEO_MISMATCH"
    assert d.action == "auto_suppress"


def test_review_at_threshold():
    """Probability == 0.30 should review."""
    d = _make(0.30)
    assert d.signal == "UNCERTAIN"
    assert d.action == "analyst_review"


def test_review_in_middle():
    d = _make(0.45)
    assert d.signal == "UNCERTAIN"
    assert d.action == "analyst_review"


def test_escalate_above_threshold():
    """Probability >= 0.60 should escalate."""
    d = _make(0.60)
    assert d.signal == "GEO_MATCH"
    assert d.action == "escalate"


def test_escalate_high():
    d = _make(0.95)
    assert d.signal == "GEO_MATCH"
    assert d.action == "escalate"


def test_explanation_contains_rule_context():
    """When rule_code is provided, explanation should mention it."""
    d = _make(0.15, rule_code="I010", checked_fields=["Name", "Place"])
    assert "I010" in d.explanation
    assert "Name" in d.explanation


def test_confidence_for_suppress():
    d = _make(0.10)
    assert d.confidence == round(1.0 - 0.10, 4)


def test_confidence_for_escalate():
    d = _make(0.80)
    assert d.confidence == 0.80
