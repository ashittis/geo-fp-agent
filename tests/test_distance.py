"""Tests for N-04 Distance Calculation (Haversine)."""

from modules.distance_calc import compute_distance


def test_same_point_zero_distance():
    result = compute_distance(51.5, -0.1, 51.5, -0.1)
    assert result.distance_km == 0.0


def test_london_to_paris():
    result = compute_distance(51.5074, -0.1278, 48.8566, 2.3522)
    # London to Paris ~340 km
    assert 300 < result.distance_km < 400


def test_distance_norm_capped():
    """Distance norm should be capped at 1.0."""
    result = compute_distance(0, 0, 0, 180)
    assert result.distance_norm <= 1.0


def test_distance_category_short():
    result = compute_distance(51.5, -0.1, 51.6, 0.0)
    # Very close — should be in a short-distance category
    assert result.distance_km < 50


def test_distance_category_long():
    result = compute_distance(51.5, -0.1, -33.9, 18.4)
    # London to Cape Town ~9600 km
    assert result.distance_km > 9000
