"""Tests for OWS Rule Definitions."""

from datetime import date
from ows.rules import (
    OWSRule, RULE_DEFINITIONS, CountryResidencyRisk,
    CountryNationalityRisk, CtrpResidencyRisk,
)


def _customer(name="John Smith", city="London", country="GB", dob=None, yob=None,
              nationality=None, entity_type="INDIVIDUAL"):
    d = {"customer_id": "C001", "name": name, "city": city, "country": country}
    if dob:
        d["dob"] = dob
    if yob:
        d["yob"] = yob
    if nationality:
        d["nationality"] = nationality
    return d


def _watchlist(name="John Smith", city="London", country="GB", dob=None, yob=None,
               entity_type="INDIVIDUAL"):
    d = {"watchlist_id": "W001", "name": name, "city": city, "country": country,
         "entity_type": entity_type, "aliases": []}
    if dob:
        d["dob"] = dob
    if yob:
        d["yob"] = yob
    return d


def _get_rule(code: str) -> OWSRule:
    for defn in RULE_DEFINITIONS:
        if defn.code == code:
            return OWSRule(defn)
    raise ValueError(f"Rule {code} not found")


def test_i050_fires_with_name_place_dob():
    rule = _get_rule("I050")
    result = rule.evaluate(
        _customer(dob=date(1990, 1, 1)),
        _watchlist(dob=date(1990, 1, 1)),
    )
    assert result is not None
    assert result.rule_code == "I050"


def test_i050_fails_without_dob():
    rule = _get_rule("I050")
    result = rule.evaluate(_customer(), _watchlist())
    assert result is None


def test_i010_fires_with_name_place_only():
    rule = _get_rule("I010")
    result = rule.evaluate(_customer(), _watchlist())
    assert result is not None
    assert result.rule_code == "I010"


def test_i010_fails_with_different_name():
    rule = _get_rule("I010")
    result = rule.evaluate(
        _customer(name="Completely Different Name"),
        _watchlist(name="John Smith"),
    )
    assert result is None


def test_i010_fails_with_different_place():
    rule = _get_rule("I010")
    result = rule.evaluate(
        _customer(city="Tokyo", country="JP"),
        _watchlist(city="London", country="GB"),
    )
    assert result is None


def test_esan_requires_entity_type():
    rule = _get_rule("E030")
    # ESAN rules should NOT fire on INDIVIDUAL watchlist entries
    result = rule.evaluate(
        _customer(name="Acme Corp"),
        _watchlist(name="Acme Corp", entity_type="INDIVIDUAL"),
    )
    assert result is None


def test_esan_fires_on_entity():
    rule = _get_rule("E030")
    result = rule.evaluate(
        _customer(name="Acme Corp"),
        _watchlist(name="Acme Corp", entity_type="ENTITY"),
    )
    assert result is not None


def test_country_residency_risk():
    rule = CountryResidencyRisk(high_risk_countries={"AF", "IR", "KP"})
    result = rule.evaluate(
        _customer(country="AF"),
        _watchlist(),
    )
    assert result is not None
    assert result.rule_code == "IR001"


def test_country_residency_no_risk():
    rule = CountryResidencyRisk(high_risk_countries={"AF", "IR", "KP"})
    result = rule.evaluate(
        _customer(country="GB"),
        _watchlist(),
    )
    assert result is None


def test_nationality_risk():
    rule = CountryNationalityRisk(high_risk_countries={"AF"})
    result = rule.evaluate(
        _customer(nationality="AF"),
        _watchlist(),
    )
    assert result is not None
    assert result.rule_code == "IN001"


def test_ctrp_risk():
    rule = CtrpResidencyRisk(ctrp_cities={"kabul", "damascus"})
    result = rule.evaluate(
        _customer(city="Kabul"),
        _watchlist(),
    )
    assert result is not None
    assert result.rule_code == "IR101"
