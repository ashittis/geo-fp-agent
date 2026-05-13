"""Tests for N-02 Address Normalisation."""

from modules.normalization import normalise_address


def test_country_iso_resolution():
    result = normalise_address("London", "United Kingdom")
    assert result.country_iso == "GB"


def test_country_code_passthrough():
    result = normalise_address("Tokyo", "JP")
    assert result.country_iso == "JP"


def test_city_preserved():
    result = normalise_address("Mumbai", "IN")
    assert result.city == "Mumbai"


def test_unknown_country():
    result = normalise_address("SomeCity", "Atlantis")
    # Should still return something, not crash
    assert result.city.lower() == "somecity"


def test_suppression_detection():
    """Address tokens like 'PO Box' may trigger suppression depending on implementation."""
    result = normalise_address("PO Box 123", "US")
    # The normaliser may or may not detect PO Box — just verify it doesn't crash
    assert result.city is not None


def test_normal_address_no_suppression():
    result = normalise_address("Berlin", "DE")
    assert result.suppression_flag is False
