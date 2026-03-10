"""
Address Change Monitor

Polls the customers table for unprocessed address changes,
runs OWS screening, then dispatches alerts through the GEO Agent pipeline.
"""

import os
import sys
import signal
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from agents.geo_agent import GeoAgent, OWSAlert
from modules.decision_engine import format_decision_report
from ows.engine import OWSEngine
from db import queries
from services.alert_service import complete_alert, store_case_result


class AddressChangeMonitor:
    """
    Event-driven monitor that detects address changes and processes them
    through OWS screening and the GEO Agent pipeline.
    """

    def __init__(self, ows_engine: OWSEngine, geo_agent: GeoAgent,
                 poll_interval: float = 5.0):
        self._ows_engine = ows_engine
        self._geo_agent = geo_agent
        self._poll_interval = poll_interval
        self._running = False

    def start(self):
        """Start the monitoring loop. Blocks until stop() is called."""
        self._running = True

        # Graceful shutdown on Ctrl+C
        def _handle_signal(sig, frame):
            print("\n\n  Shutdown signal received. Stopping monitor...")
            self._running = False

        signal.signal(signal.SIGINT, _handle_signal)

        print(_separator())
        print("  Waiting for address changes... (poll: {:.0f}s)".format(self._poll_interval))
        print(_separator())

        while self._running:
            changes = queries.poll_address_changes(limit=50)
            if changes:
                for customer in changes:
                    self._process_change(customer)
            else:
                time.sleep(self._poll_interval)

        print("\n  Monitor stopped.")

    def stop(self):
        """Signal the monitor to stop after current iteration."""
        self._running = False

    def process_single(self, customer: dict):
        """Process a single customer change (used for immediate processing after simulation)."""
        self._process_change(customer)

    def _process_change(self, customer: dict):
        """Process a single address change through OWS + GEO pipeline."""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cust_id = customer["customer_id"]

        prev_city = customer.get("previous_city") or "Unknown"
        prev_country = customer.get("previous_country") or "??"

        print(f"\n[{now}] Address change detected\n")
        print(f"  Customer ID : {cust_id}")
        print(f"  Name        : {customer['name']}")
        print(f"  Old Address : {prev_city}, {prev_country}")
        print(f"  New Address : {customer['city']}, {customer['country']}")

        # OWS Screening
        print(f"\n[{now}] OWS Screening\n")
        matches = self._ows_engine.screen_customer(customer)

        triggered_rules = sorted(set(m.rule_code for m in matches))
        print(f"  Rules evaluated : {self._ows_engine.rule_count}")
        print(f"  Matches found   : {len(matches)}")
        print(f"  Rules triggered : {', '.join(triggered_rules) if triggered_rules else 'None'}")

        if not matches:
            queries.mark_address_change_processed(cust_id)
            print(f"\n  No watchlist matches. Customer cleared.")
            print(_separator())
            return

        # Generate alerts in DB
        alert_ids = self._ows_engine.generate_alerts(matches)

        # Process each alert through GEO pipeline
        total_start = time.perf_counter()
        results = {"SUPPRESSED": 0, "REVIEW": 0, "ESCALATED": 0}

        for idx, (match, alert_id) in enumerate(zip(matches, alert_ids), 1):
            print(f"\n[{now}] GEO Pipeline \u2014 Alert {idx}/{len(matches)}\n")
            print(f"  Customer   : {match.customer_name} ({match.customer_city}, {match.customer_country})")
            print(f"  Watchlist  : {match.watchlist_name} ({match.watchlist_city}, {match.watchlist_country})")
            print(f"  Rule       : {match.rule_code} ({_rule_description(match.rule_code)})")

            ows_alert = OWSAlert(
                alert_id=alert_id,
                customer_name=match.customer_name,
                customer_city=match.customer_city or customer["city"],
                customer_country=match.customer_country or customer["country"],
                watchlist_name=match.watchlist_name,
                watchlist_city=match.watchlist_city,
                watchlist_country=match.watchlist_country,
                dob_match="DOB" in match.checked_fields,
                rule_triggered=match.rule_code,
                customer_id=match.customer_id,
                watchlist_id=match.watchlist_id,
                rule_family=match.rule_family,
                rule_code=match.rule_code,
                match_score=match.match_score,
            )

            decision = self._geo_agent.process_alert(ows_alert, verbose=False)

            print(f"  Distance   : {decision.feature_vector[0]:.1f} km")
            print(f"  Probability: {decision.geo_match_probability:.4f}")

            status_label = {
                "GEO_MISMATCH": "FALSE POSITIVE \u2192 SUPPRESS",
                "UNCERTAIN": "UNCERTAIN \u2192 REVIEW",
                "GEO_MATCH": "TRUE MATCH \u2192 ESCALATE",
            }
            print(f"  Decision   : {status_label.get(decision.signal, decision.signal)}")

            # Print explanation
            if decision.explanation:
                print(f"\n  Explanation:")
                # Split long explanation into readable lines
                sentences = [s.strip() for s in decision.explanation.split(".") if s.strip()]
                for sentence in sentences[:4]:
                    print(f"    - {sentence}")

            # Update alert status and store case
            complete_alert(alert_id, decision.signal)

            city_pair_key = "|".join(sorted([
                (match.customer_city or "").lower(),
                (match.watchlist_city or "").lower(),
            ]))

            store_case_result(
                alert_id=alert_id,
                customer_id=match.customer_id,
                watchlist_id=match.watchlist_id,
                customer_city=match.customer_city or customer["city"],
                customer_country=match.customer_country or customer["country"],
                watchlist_city=match.watchlist_city,
                watchlist_country=match.watchlist_country,
                feature_vector=decision.feature_vector,
                city_pair_key=city_pair_key,
                risk_score=decision.geo_match_probability,
                final_decision=decision.signal,
            )

            status_map = {"GEO_MISMATCH": "SUPPRESSED", "UNCERTAIN": "REVIEW", "GEO_MATCH": "ESCALATED"}
            results[status_map.get(decision.signal, "REVIEW")] += 1

        elapsed = time.perf_counter() - total_start

        # Summary
        print(f"\n[{now}] Summary\n")
        print(f"  Total alerts     : {len(matches)}")
        print(f"  Suppressed       : {results['SUPPRESSED']}")
        print(f"  Review           : {results['REVIEW']}")
        print(f"  Escalated        : {results['ESCALATED']}")
        print(f"  Processing time  : {elapsed:.2f}s")

        # Mark as processed
        queries.mark_address_change_processed(cust_id)

        print(_separator())
        print("  Waiting for next address change... (poll: {:.0f}s)".format(self._poll_interval))
        print(_separator())


def _separator() -> str:
    return "\n" + "\u2500" * 55


def _rule_description(rule_code: str) -> str:
    """Short human-readable description of a rule code."""
    descriptions = {
        "I050": "checks Name, Place, DOB",
        "I040": "checks Name, Place, YOB",
        "I030": "checks Name, Place, DOB, DOB Diff",
        "I020": "checks Name, Place, YOB, DOB Diff",
        "I010": "checks Name, Place",
        "E030": "checks Name, Place (entity)",
        "E020": "checks Name, Place (entity)",
        "E010": "checks Name, Place (entity)",
        "IR001": "residency country risk",
        "IN001": "nationality country risk",
        "IR101": "CTRP city risk",
    }
    return descriptions.get(rule_code, rule_code)
