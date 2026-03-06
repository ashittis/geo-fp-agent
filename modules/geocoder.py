"""
Geo Enrichment Module (N-03)

Resolves normalised city+country pairs to WGS84 lat/lon coordinates
using a local lookup table with LRU caching.
"""

import csv
import os
from dataclasses import dataclass
from functools import lru_cache

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")


@dataclass
class GeoCoordinate:
    lat: float
    lon: float
    city: str
    country: str
    population: int
    region: str
    source: str  # "cache", "lookup", "fallback"


class Geocoder:
    """Local geocoder backed by city_coordinates.csv with LRU cache."""

    def __init__(self):
        self._city_db: dict[str, GeoCoordinate] = {}
        self._load_database()

    def _load_database(self):
        """Load city coordinate database from CSV."""
        csv_path = os.path.join(DATA_DIR, "city_coordinates.csv")
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                key = self._make_key(row["city"], row["country"])
                self._city_db[key] = GeoCoordinate(
                    lat=float(row["lat"]),
                    lon=float(row["lon"]),
                    city=row["city"],
                    country=row["country"],
                    population=int(row["population"]),
                    region=row["region"],
                    source="lookup",
                )
                # Also index by lowercase city name alone for fuzzy fallback
                city_key = row["city"].lower()
                if city_key not in self._city_db:
                    self._city_db[city_key] = self._city_db[key]

    @staticmethod
    def _make_key(city: str, country: str) -> str:
        return f"{city.lower().strip()}|{country.upper().strip()}"

    @lru_cache(maxsize=4096)
    def geocode(self, city: str, country_iso: str) -> GeoCoordinate | None:
        """
        Resolve a city+country pair to coordinates.

        Lookup order:
        1. Exact city|country key
        2. City-only fallback (ambiguous but useful for common cities)
        """
        key = self._make_key(city, country_iso)
        if key in self._city_db:
            coord = self._city_db[key]
            return GeoCoordinate(
                lat=coord.lat, lon=coord.lon,
                city=coord.city, country=coord.country,
                population=coord.population, region=coord.region,
                source="cache",
            )

        # Fallback: city name only
        city_key = city.lower().strip()
        if city_key in self._city_db:
            coord = self._city_db[city_key]
            return GeoCoordinate(
                lat=coord.lat, lon=coord.lon,
                city=coord.city, country=coord.country,
                population=coord.population, region=coord.region,
                source="fallback",
            )

        return None

    def get_population(self, city: str, country_iso: str) -> int:
        """Return city population, 0 if unknown."""
        coord = self.geocode(city, country_iso)
        return coord.population if coord else 0

    def get_region(self, city: str, country_iso: str) -> str:
        """Return geographic macro-region, empty if unknown."""
        coord = self.geocode(city, country_iso)
        return coord.region if coord else ""
