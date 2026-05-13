"""End-to-end pipeline tests: OWSAlert -> GeoDecision."""

from agents.geo_agent import GeoAgent, OWSAlert


def test_clear_false_positive(geo_agent):
    """A customer in London matched against a watchlist entry in Kabul should suppress."""
    alert = OWSAlert(
        alert_id="E2E-FP-001",
        customer_name="Ahmad Khan",
        customer_city="London",
        customer_country="GB",
        watchlist_name="Ahmad Khan",
        watchlist_city="Kabul",
        watchlist_country="AF",
        rule_code="I010",
    )
    decision = geo_agent.process_alert(alert)
    # Large distance, different country -> likely FP
    assert decision.signal == "GEO_MISMATCH"
    assert decision.action == "auto_suppress"
    assert decision.geo_match_probability < 0.30


def test_clear_true_match(geo_agent):
    """Same city, same country should escalate or at least not suppress."""
    alert = OWSAlert(
        alert_id="E2E-TP-001",
        customer_name="John Smith",
        customer_city="London",
        customer_country="GB",
        watchlist_name="John Smith",
        watchlist_city="London",
        watchlist_country="GB",
        rule_code="I050",
    )
    decision = geo_agent.process_alert(alert)
    # Same location -> should NOT be suppressed
    assert decision.signal != "GEO_MISMATCH"
    assert decision.geo_match_probability >= 0.30


def test_pipeline_returns_11d_vector(geo_agent):
    alert = OWSAlert(
        alert_id="E2E-VEC-001",
        customer_name="Test User",
        customer_city="Dubai",
        customer_country="AE",
        watchlist_name="Test Entry",
        watchlist_city="Mumbai",
        watchlist_country="IN",
    )
    decision = geo_agent.process_alert(alert)
    assert len(decision.feature_vector) == 11


def test_pipeline_geocode_failure_returns_uncertain(geo_agent):
    """Unknown cities should produce UNCERTAIN fallback."""
    alert = OWSAlert(
        alert_id="E2E-FAIL-001",
        customer_name="Test",
        customer_city="Nonexistentville",
        customer_country="XX",
        watchlist_name="Test",
        watchlist_city="Nowhereland",
        watchlist_country="YY",
    )
    decision = geo_agent.process_alert(alert)
    assert decision.signal == "UNCERTAIN"
    assert decision.geo_match_probability == 0.5
