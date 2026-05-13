"""
Address Change Simulator

Provides utilities to simulate customer address changes for testing
the monitoring pipeline without requiring manual SQL.
"""

import os
import sys
import random

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db import queries
from utils.logging_config import get_logger

logger = get_logger(__name__)

# Pool of cities to use as new addresses
CITY_POOL = [
    ("London", "GB"), ("Toronto", "CA"), ("Dubai", "AE"),
    ("Mumbai", "IN"), ("Istanbul", "TR"), ("Paris", "FR"),
    ("Karachi", "PK"), ("Jeddah", "SA"), ("Sydney", "AU"),
    ("Nairobi", "KE"), ("Lagos", "NG"), ("Sao Paulo", "BR"),
    ("Berlin", "DE"), ("Tokyo", "JP"), ("Seoul", "KR"),
    ("Tehran", "IR"), ("Kabul", "AF"), ("Damascus", "SY"),
    ("Baghdad", "IQ"), ("Riyadh", "SA"), ("Cairo", "EG"),
    ("Lucknow", "IN"), ("Lahore", "PK"), ("Dhaka", "BD"),
    ("Colombo", "LK"), ("Muscat", "OM"), ("Doha", "QA"),
]

COUNTRY_NAMES = {
    "IN": "India", "PK": "Pakistan", "AF": "Afghanistan", "SY": "Syria",
    "IR": "Iran", "IQ": "Iraq", "DE": "Germany", "GB": "United Kingdom",
    "FR": "France", "US": "United States", "TR": "Turkey", "SA": "Saudi Arabia",
    "AE": "UAE", "EG": "Egypt", "NG": "Nigeria", "KE": "Kenya",
    "ZA": "South Africa", "BR": "Brazil", "CN": "China", "JP": "Japan",
    "KR": "South Korea", "KP": "North Korea", "RU": "Russia", "SE": "Sweden",
    "NL": "Netherlands", "CA": "Canada", "AU": "Australia", "LB": "Lebanon",
    "JO": "Jordan", "SO": "Somalia", "SD": "Sudan", "LY": "Libya",
    "CU": "Cuba", "BD": "Bangladesh", "NP": "Nepal", "LK": "Sri Lanka",
    "OM": "Oman", "QA": "Qatar",
}


class AddressChangeSimulator:
    """Simulates customer address changes for testing."""

    def simulate_random_changes(self, n: int = 1, seed: int = None) -> list[dict]:
        """
        Pick n random customers and assign new random addresses.
        Returns list of updated customer records.
        """
        if seed is not None:
            random.seed(seed)

        customers = queries.get_all_customers(limit=200)
        if not customers:
            logger.warning("No customers found. Run --seed first.")
            return []

        # Pick customers that have watchlist matches (more interesting)
        candidates_with_matches = []
        candidates_without = []
        for cust in customers:
            wl_matches = queries.find_watchlist_matches(cust["name"])
            if wl_matches:
                candidates_with_matches.append(cust)
            else:
                candidates_without.append(cust)

        # Prefer customers with watchlist matches
        pool = candidates_with_matches if candidates_with_matches else candidates_without
        selected = random.sample(pool, min(n, len(pool)))

        results = []
        for cust in selected:
            current_city = (cust.get("city") or "").lower()
            current_country = (cust.get("country") or "").upper()
            # Pick a new (city, country) pair different from current location
            candidates = [
                (c, cc) for c, cc in CITY_POOL
                if not (c.lower() == current_city and cc.upper() == current_country)
            ]
            if not candidates:
                candidates = [("London", "GB")]

            new_city, new_country = random.choice(candidates)
            new_address = f"{new_city}, {COUNTRY_NAMES.get(new_country, new_country)}"

            updated = queries.update_customer_address(
                customer_id=cust["customer_id"],
                new_address=new_address,
                new_city=new_city,
                new_country=new_country,
            )
            if updated:
                results.append(updated)

        return results

    def simulate_specific_change(self, customer_id: str,
                                  new_city: str, new_country: str) -> dict | None:
        """Update a specific customer's address."""
        new_address = f"{new_city}, {COUNTRY_NAMES.get(new_country, new_country)}"
        return queries.update_customer_address(
            customer_id=customer_id,
            new_address=new_address,
            new_city=new_city,
            new_country=new_country,
        )

    def simulate_granular_change(self, customer_id: str,
                                  change_field: str, new_value: str) -> dict | None:
        """
        Change a single address field on a customer (e.g. just house_or_building).
        Valid change_field values: house_or_building, flat_or_apt_num, street,
                                   district, state_or_province, postal_code,
                                   city, country.
        The addr_hash will differ from the stored hash, so address_change_detected_at
        is set and the monitor will wake up and trigger OWS screening.
        """
        customer = queries.get_customer(customer_id)
        if not customer:
            logger.warning(f"Customer {customer_id} not found.")
            return None

        # Apply the single-field change on top of existing values
        fields = {
            "new_city": customer.get("city") or "",
            "new_country": customer.get("country") or "",
            "street": customer.get("street"),
            "house_or_building": customer.get("house_or_building"),
            "flat_or_apt_num": customer.get("flat_or_apt_num"),
            "district": customer.get("district"),
            "state_or_province": customer.get("state_or_province"),
            "postal_code": customer.get("postal_code"),
        }

        if change_field in ("city", "new_city"):
            fields["new_city"] = new_value
        elif change_field in ("country", "new_country"):
            fields["new_country"] = new_value
        elif change_field in fields:
            fields[change_field] = new_value
        else:
            logger.warning(f"Unknown change_field: {change_field}")
            return None

        city = fields["new_city"]
        country = fields["new_country"]
        country_name = COUNTRY_NAMES.get(country, country)
        house = fields["house_or_building"] or ""
        street = fields["street"] or ""
        new_address = f"{house} {street}, {city}, {country_name}".strip(", ")

        return queries.update_customer_address(
            customer_id=customer_id,
            new_address=new_address,
            new_city=city,
            new_country=country,
            street=fields["street"],
            house_or_building=fields["house_or_building"],
            flat_or_apt_num=fields["flat_or_apt_num"],
            district=fields["district"],
            state_or_province=fields["state_or_province"],
            postal_code=fields["postal_code"],
        )
