"""
OWS Screening Engine

Simulates Oracle Watchlist Screening. Given a customer with an address change,
searches the watchlist using realistic matching rules and produces structured alerts.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from .models import OWSMatchResult
from .rules import OWSRule, get_all_rules


class OWSEngine:
    """
    OWS (Oracle Watchlist Screening) simulation engine.

    Screens a customer against the watchlist using configurable rules.
    Pre-filters watchlist by name similarity before applying expensive rules.
    """

    def __init__(self, rules: list[OWSRule] = None, name_threshold: float = 0.75):
        self._rules = rules or []
        self._name_threshold = name_threshold
        self._high_risk_countries: set[str] = set()
        self._ctrp_cities: set[str] = set()

    def init_from_db(self):
        """Load reference data and configure rules from PostgreSQL."""
        from db.queries import get_high_risk_countries, get_ctrp_cities

        hr_rows = get_high_risk_countries()
        self._high_risk_countries = {r["country_code"] for r in hr_rows}

        self._ctrp_cities = get_ctrp_cities()

        self._rules = get_all_rules(
            high_risk_countries=self._high_risk_countries,
            ctrp_cities=self._ctrp_cities,
        )

    def screen_customer(self, customer: dict) -> list[OWSMatchResult]:
        """
        Screen a customer against the entire watchlist.

        Uses ILIKE pre-filtering to reduce the number of fuzzy comparisons.
        Country risk rules are evaluated independently of watchlist entries.

        Returns list of OWSMatchResult (one per rule that fired).
        """
        from db.queries import get_watchlist_by_name_fuzzy

        matches: list[OWSMatchResult] = []
        seen_keys: set[str] = set()

        # Get watchlist candidates via name pre-filter
        candidates = get_watchlist_by_name_fuzzy(customer.get("name", ""))

        # Evaluate ISAN and ESAN rules against each candidate
        for wl_entry in candidates:
            for rule in self._rules:
                if rule.rule_family == "COUNTRY_RISK":
                    continue  # Country risk rules don't need watchlist pairing

                result = rule.evaluate(customer, wl_entry, self._name_threshold)
                if result:
                    # Deduplicate: same customer+watchlist+rule_code
                    key = f"{result.customer_id}|{result.watchlist_id}|{result.rule_code}"
                    if key not in seen_keys:
                        seen_keys.add(key)
                        matches.append(result)

        # Evaluate country risk rules (these don't match against specific watchlist entries)
        # For country risk, we create one alert per rule that fires, paired with a
        # placeholder watchlist entry (the first candidate if any, or empty)
        placeholder_wl = candidates[0] if candidates else {
            "watchlist_id": "", "name": "", "city": "", "country": "",
            "entity_type": "INDIVIDUAL",
        }
        for rule in self._rules:
            if rule.rule_family != "COUNTRY_RISK":
                continue
            result = rule.evaluate(customer, placeholder_wl, self._name_threshold)
            if result:
                key = f"{result.customer_id}|{result.rule_code}"
                if key not in seen_keys:
                    seen_keys.add(key)
                    matches.append(result)

        return matches

    def generate_alerts(self, matches: list[OWSMatchResult]) -> list[str]:
        """
        Insert each match as a new alert row in the alerts table.
        Returns list of alert IDs.
        """
        from db.queries import create_alert

        alert_ids = []
        for match in matches:
            if not match.customer_id or not match.watchlist_id:
                continue
            alert_id = create_alert(
                customer_id=match.customer_id,
                watchlist_id=match.watchlist_id,
                reason=f"OWS_{match.rule_code}",
                rule_family=match.rule_family,
                rule_code=match.rule_code,
                match_fields={"checked_fields": match.checked_fields},
                match_score=match.match_score,
            )
            alert_ids.append(alert_id)
        return alert_ids

    @property
    def rule_count(self) -> int:
        return len(self._rules)

    @property
    def rule_codes(self) -> list[str]:
        return [r.rule_code for r in self._rules]
