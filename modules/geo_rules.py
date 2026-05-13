"""
Geo Rule Engine (N-05)

10 deterministic rules that produce binary signals for the ML model.
Rules do not make final decisions — they generate features.

Phase 1: CTRP locations loaded from PostgreSQL.
"""

from dataclasses import dataclass

import config

# Metropolitan clusters: cities that are functionally the same urban area
METRO_CLUSTERS = {
    frozenset({"Dubai", "Sharjah", "Abu Dhabi"}): "UAE Metro",
    frozenset({"San Francisco", "Oakland"}): "SF Bay Area",
    frozenset({"London", "Manchester"}): "UK Metro",  # loose
    frozenset({"Tokyo", "Osaka"}): "Japan Metro",  # loose
    frozenset({"Delhi", "New Delhi"}): "Delhi NCR",
    frozenset({"Strasbourg", "Kehl"}): "Rhine Border",
}

# City names that exist in multiple countries
COMMON_CITY_NAMES = {
    "springfield", "birmingham", "santiago", "san jose", "san josé",
    "georgetown", "alexandria", "cambridge", "richmond", "portland",
    "victoria", "hamilton", "kingston", "newcastle", "dublin",
    "tripoli", "valencia", "leon", "toledo", "columbia",
}

MEGA_CITY_THRESHOLD = config.MEGA_CITY_THRESHOLD


@dataclass
class RuleSignals:
    """Output of all 10 deterministic rules."""
    country_match: int = 0
    city_match: int = 0
    region_match: int = 0
    city_hierarchy_anomaly: int = 0
    ctrp_triggered: int = 0
    suppression_flag: int = 0
    border_proximity: int = 0
    metro_cluster_match: int = 0
    common_city_name: int = 0
    migration_plausible: int = 0
    common_city_penalty: int = 0
    sanctions_proximity: int = 0


class GeoRuleEngine:
    """Evaluates 10 deterministic geographic rules."""

    def __init__(self):
        self._ctrp_locations: set[str] = set()
        self._loaded = False

    def load_from_db(self):
        """Load CTRP locations from PostgreSQL."""
        from db.queries import get_ctrp_cities
        self._ctrp_locations = get_ctrp_cities()
        self._loaded = True

    def load_from_csv(self):
        """Fallback: Load CTRP from CSV (for training/offline use)."""
        import csv
        import os

        data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
        csv_path = os.path.join(data_dir, "ctrp_locations.csv")
        if os.path.exists(csv_path):
            with open(csv_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    self._ctrp_locations.add(row["city"].lower())
        self._loaded = True

    def evaluate(
        self,
        customer_city: str,
        customer_country: str,
        customer_region: str,
        watchlist_city: str,
        watchlist_country: str,
        watchlist_region: str,
        distance_km: float,
        customer_population: int,
        diaspora_probability: float,
        address_suppression: bool,
    ) -> RuleSignals:
        """Run all 10 rules and return binary signals."""
        if not self._loaded:
            self.load_from_csv()

        signals = RuleSignals()

        # Rule 1: Country mismatch
        signals.country_match = 1 if customer_country == watchlist_country else 0

        # Rule 2: City hierarchy anomaly + city_match
        city_match = (customer_city.lower() == watchlist_city.lower())
        signals.city_match = 1 if city_match else 0
        if city_match and signals.country_match == 0:
            signals.city_hierarchy_anomaly = 1

        # Region match
        signals.region_match = 1 if (customer_region and customer_region == watchlist_region) else 0

        # Rule 3: CTRP location validation — fires if either party is in a CTRP city
        if (watchlist_city.lower() in self._ctrp_locations or
                customer_city.lower() in self._ctrp_locations):
            signals.ctrp_triggered = 1

        # Rule 4: Address token suppression
        if address_suppression:
            signals.suppression_flag = 1
            signals.city_match = 0  # forcibly override

        # Rule 5: Border proximity
        if distance_km < config.BORDER_PROXIMITY_KM and signals.country_match == 0:
            signals.border_proximity = 1

        # Rule 6: Metropolitan cluster
        cust_lower = customer_city.lower().title()
        watch_lower = watchlist_city.lower().title()
        for cluster_cities in METRO_CLUSTERS:
            if cust_lower in cluster_cities and watch_lower in cluster_cities:
                signals.metro_cluster_match = 1
                break

        # Rule 7: Common city name flag
        if customer_city.lower() in COMMON_CITY_NAMES or watchlist_city.lower() in COMMON_CITY_NAMES:
            signals.common_city_name = 1

        # Rule 8: Migration plausibility
        if diaspora_probability > config.DIASPORA_PLAUSIBLE_THRESHOLD:
            signals.migration_plausible = 1

        # Rule 9: Population density (name collision pressure)
        if customer_population > MEGA_CITY_THRESHOLD:
            signals.common_city_penalty = 1

        # Rule 10: Sanctions proximity
        if distance_km < config.SANCTIONS_PROXIMITY_KM and signals.ctrp_triggered == 1:
            signals.sanctions_proximity = 1

        return signals
