"""Tests for OWS Engine (deduplication and rule orchestration)."""

from unittest.mock import patch, MagicMock
from ows.engine import OWSEngine
from ows.models import OWSMatchResult


def _make_match(customer_id="C1", watchlist_id="W1", rule_code="I010",
                rule_family="ISAN", score=0.8):
    return OWSMatchResult(
        customer_id=customer_id, watchlist_id=watchlist_id,
        rule_family=rule_family, rule_code=rule_code,
        checked_fields=["Name", "Place"], match_score=score,
        customer_name="Test", customer_city="London", customer_country="GB",
        watchlist_name="Test WL", watchlist_city="London", watchlist_country="GB",
    )


def test_engine_initializes_with_rules():
    engine = OWSEngine()
    assert engine.rule_count == 0
    # After adding rules manually
    from ows.rules import get_all_rules
    engine._rules = get_all_rules()
    assert engine.rule_count == 11  # 8 ISAN/ESAN + 3 country risk


def test_generate_alerts_skips_empty_ids():
    """Alerts with empty customer_id or watchlist_id should be skipped."""
    engine = OWSEngine()
    match_no_customer = _make_match(customer_id="", watchlist_id="W1")
    match_no_watchlist = _make_match(customer_id="C1", watchlist_id="")

    with patch("db.queries.create_alert") as mock_create:
        result = engine.generate_alerts([match_no_customer, match_no_watchlist])
        mock_create.assert_not_called()
        assert result == []
