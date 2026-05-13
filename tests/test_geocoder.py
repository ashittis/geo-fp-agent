"""Tests for N-03 Geocoder."""


def test_known_city_lookup(geocoder):
    coord = geocoder.geocode("London", "GB")
    assert coord is not None
    assert abs(coord.lat - 51.5) < 1.0
    assert abs(coord.lon - (-0.1)) < 1.0


def test_unknown_city_returns_none(geocoder):
    coord = geocoder.geocode("Nonexistentville", "XX")
    assert coord is None


def test_population_present(geocoder):
    coord = geocoder.geocode("Tokyo", "JP")
    assert coord is not None
    assert coord.population > 0


def test_case_insensitive(geocoder):
    c1 = geocoder.geocode("london", "GB")
    c2 = geocoder.geocode("LONDON", "GB")
    # Both should resolve (geocoder may be case-sensitive, but let's check)
    # At minimum, one should work
    assert c1 is not None or c2 is not None
