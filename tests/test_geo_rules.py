"""Tests for N-05 Geo Rules Engine."""

import config


def test_country_match(rule_engine):
    signals = rule_engine.evaluate(
        customer_city="London", customer_country="GB",
        customer_region="Europe", watchlist_city="Manchester", watchlist_country="GB",
        watchlist_region="Europe", distance_km=300, customer_population=9_000_000,
        diaspora_probability=0.0, address_suppression=False,
    )
    assert signals.country_match == 1


def test_country_mismatch(rule_engine):
    signals = rule_engine.evaluate(
        customer_city="London", customer_country="GB",
        customer_region="Europe", watchlist_city="Kabul", watchlist_country="AF",
        watchlist_region="Asia", distance_km=5700, customer_population=9_000_000,
        diaspora_probability=0.1, address_suppression=False,
    )
    assert signals.country_match == 0


def test_city_match(rule_engine):
    signals = rule_engine.evaluate(
        customer_city="Dubai", customer_country="AE",
        customer_region="", watchlist_city="Dubai", watchlist_country="AE",
        watchlist_region="", distance_km=0, customer_population=3_000_000,
        diaspora_probability=0.0, address_suppression=False,
    )
    assert signals.city_match == 1


def test_border_proximity(rule_engine):
    signals = rule_engine.evaluate(
        customer_city="Strasbourg", customer_country="FR",
        customer_region="Europe", watchlist_city="Kehl", watchlist_country="DE",
        watchlist_region="Europe", distance_km=5, customer_population=300_000,
        diaspora_probability=0.0, address_suppression=False,
    )
    assert signals.border_proximity == 1


def test_no_border_proximity_when_far(rule_engine):
    signals = rule_engine.evaluate(
        customer_city="London", customer_country="GB",
        customer_region="Europe", watchlist_city="Berlin", watchlist_country="DE",
        watchlist_region="Europe", distance_km=900, customer_population=9_000_000,
        diaspora_probability=0.0, address_suppression=False,
    )
    assert signals.border_proximity == 0


def test_metro_cluster(rule_engine):
    signals = rule_engine.evaluate(
        customer_city="Dubai", customer_country="AE",
        customer_region="", watchlist_city="Sharjah", watchlist_country="AE",
        watchlist_region="", distance_km=15, customer_population=3_000_000,
        diaspora_probability=0.0, address_suppression=False,
    )
    assert signals.metro_cluster_match == 1


def test_migration_plausible(rule_engine):
    signals = rule_engine.evaluate(
        customer_city="London", customer_country="GB",
        customer_region="", watchlist_city="Karachi", watchlist_country="PK",
        watchlist_region="", distance_km=6000, customer_population=9_000_000,
        diaspora_probability=0.35, address_suppression=False,
    )
    assert signals.migration_plausible == 1


def test_mega_city_penalty(rule_engine):
    signals = rule_engine.evaluate(
        customer_city="Mumbai", customer_country="IN",
        customer_region="", watchlist_city="Delhi", watchlist_country="IN",
        watchlist_region="", distance_km=1400, customer_population=20_000_000,
        diaspora_probability=0.0, address_suppression=False,
    )
    assert signals.common_city_penalty == 1


def test_suppression_overrides_city_match(rule_engine):
    signals = rule_engine.evaluate(
        customer_city="London", customer_country="GB",
        customer_region="", watchlist_city="London", watchlist_country="GB",
        watchlist_region="", distance_km=0, customer_population=9_000_000,
        diaspora_probability=0.0, address_suppression=True,
    )
    assert signals.suppression_flag == 1
    assert signals.city_match == 0
