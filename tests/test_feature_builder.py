"""Tests for N-06 Feature Builder."""

from modules.feature_builder import (
    build_feature_vector, compute_address_similarity, FEATURE_NAMES,
)
from modules.geo_rules import RuleSignals
from modules.distance_calc import compute_distance


def test_vector_is_11d():
    dist = compute_distance(51.5, -0.1, 48.8, 2.3)
    signals = RuleSignals(country_match=0, city_match=0)
    vec = build_feature_vector(dist, signals, 0.1, 0.5, 0.3)
    assert len(vec) == 11
    assert len(vec) == len(FEATURE_NAMES)


def test_address_similarity_identical():
    sim = compute_address_similarity("London, GB", "London, GB")
    assert sim > 0.95


def test_address_similarity_different():
    sim = compute_address_similarity("London, GB", "Kabul, AF")
    assert sim < 0.5


def test_address_similarity_empty():
    sim = compute_address_similarity("", "London, GB")
    assert sim == 0.0


def test_feature_vector_distance_in_first_position():
    dist = compute_distance(51.5, -0.1, 48.8, 2.3)
    signals = RuleSignals()
    vec = build_feature_vector(dist, signals, 0.0, 0.5, 0.5)
    assert vec[0] == dist.distance_km
    assert vec[1] == dist.distance_norm
