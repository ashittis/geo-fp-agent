"""
GEO Location Agent -- Demo Pipeline

Phase 1: PostgreSQL-backed pipeline with address-change alert triggering.
Also supports legacy CSV mode via --csv flag.

Usage:
    python main.py          # Run with PostgreSQL (Phase 1)
    python main.py --csv    # Run with CSV files (legacy)
    python main.py --seed   # Seed database then run demo
"""

import os
import sys

# Ensure imports work from project root
sys.path.insert(0, os.path.dirname(__file__))

from agents.geo_agent import GeoAgent, OWSAlert
from modules.decision_engine import format_decision_report


def run_legacy_demo():
    """Original CSV-based demo (unchanged pipeline)."""
    print("=" * 70)
    print("  GEO LOCATION AGENT -- False Positive Reduction Pipeline")
    print("  Mode: CSV (Legacy)")
    print("=" * 70)

    agent = GeoAgent(use_db=False)
    print(f"\n  Historical memory: {agent.memory.size} cases loaded")
    print(f"  ML model: {'loaded' if agent.model else 'NOT loaded (using heuristic)'}")

    _run_test_cases(agent)


def run_db_demo(seed_first: bool = False):
    """Phase 1: PostgreSQL-backed demo with address-change alerts."""
    print("=" * 70)
    print("  GEO LOCATION AGENT -- False Positive Reduction Pipeline")
    print("  Mode: PostgreSQL (Phase 1)")
    print("=" * 70)

    # Optionally seed the database
    if seed_first:
        print("\n  Seeding database...")
        from db.seed_data import seed_all
        seed_all()

    # Test database connection
    from db.connection import test_connection
    if not test_connection():
        print("\n  ERROR: Cannot connect to PostgreSQL database.")
        print("  Make sure the database 'geo_screening_system' exists and is running.")
        print("  Run: python main.py --seed  to create and seed the database.")
        print("  Or use: python main.py --csv  for legacy CSV mode.")
        return

    # Initialize agent with PostgreSQL backend
    print("\nInitializing Geo Agent (PostgreSQL mode)...")
    agent = GeoAgent(use_db=True)
    print(f"  Historical memory: {agent.memory.size} cases loaded")
    print(f"  ML model: {'loaded' if agent.model else 'NOT loaded (using heuristic)'}")

    # Demo 1: Run standard test cases through pipeline
    print("\n" + "=" * 70)
    print("  PART 1: Standard Pipeline Test Cases")
    print("=" * 70)
    _run_test_cases(agent)

    # Demo 2: Simulate address-change alert flow
    print("\n" + "=" * 70)
    print("  PART 2: Address-Change Alert Flow (Phase 1)")
    print("=" * 70)
    _run_address_change_demo(agent)


def _run_test_cases(agent: GeoAgent):
    """Run the standard test cases through the pipeline."""

    test_cases = [
        {
            "name": "Ahmed Khan -- Mumbai vs Kabul (Expected: FP)",
            "alert": OWSAlert(
                alert_id="GEO-2024-00847",
                customer_name="Ahmed Khan",
                customer_city="Mumbai",
                customer_country="India",
                watchlist_name="Ahmed Khan",
                watchlist_city="Kabul",
                watchlist_country="Afghanistan",
                dob_match=True,
                rule_triggered="I050",
            ),
        },
        {
            "name": "Mohammed Ali -- Dubai vs Dubai (Expected: Match)",
            "alert": OWSAlert(
                alert_id="GEO-2024-00848",
                customer_name="Mohammed Ali",
                customer_city="Dubai",
                customer_country="UAE",
                watchlist_name="Mohammed Ali",
                watchlist_city="Dubai",
                watchlist_country="UAE",
                dob_match=True,
                rule_triggered="I030",
            ),
        },
        {
            "name": "Wei Zhang -- London vs Pyongyang (Expected: Uncertain/Escalate)",
            "alert": OWSAlert(
                alert_id="GEO-2024-00849",
                customer_name="Wei Zhang",
                customer_city="London",
                customer_country="UK",
                watchlist_name="Wei Zhang",
                watchlist_city="Pyongyang",
                watchlist_country="North Korea",
                dob_match=True,
                rule_triggered="I050",
            ),
        },
        {
            "name": "Fatima Al-Hassan -- Berlin vs Damascus (Expected: Uncertain)",
            "alert": OWSAlert(
                alert_id="GEO-2024-00850",
                customer_name="Fatima Al-Hassan",
                customer_city="Berlin",
                customer_country="Germany",
                watchlist_name="Fatima Al-Hassan",
                watchlist_city="Damascus",
                watchlist_country="Syria",
                dob_match=True,
                rule_triggered="I050",
            ),
        },
        {
            "name": "Hans Mueller -- Strasbourg vs Kehl (Expected: Match/Uncertain)",
            "alert": OWSAlert(
                alert_id="GEO-2024-00851",
                customer_name="Hans Mueller",
                customer_city="Strasbourg",
                customer_country="France",
                watchlist_name="Hans Mueller",
                watchlist_city="Kehl",
                watchlist_country="Germany",
                dob_match=True,
                rule_triggered="I030",
            ),
        },
    ]

    decisions = []
    for tc in test_cases:
        print(f"\n{'-' * 70}")
        print(f"  TEST: {tc['name']}")
        print(f"{'-' * 70}")
        decision = agent.process_alert(tc["alert"], verbose=True)
        print("\n" + format_decision_report(decision))
        decisions.append((tc["name"], decision))

    # Summary
    print("\n" + "=" * 70)
    print("  PIPELINE SUMMARY")
    print("=" * 70)
    print(f"\n  {'Alert':45s} {'Prob':>8s} {'Signal':>15s} {'Action':>18s}")
    print(f"  {'-'*45} {'-'*8} {'-'*15} {'-'*18}")
    for name, dec in decisions:
        short_name = name[:45]
        print(f"  {short_name:45s} {dec.geo_match_probability:>8.4f} "
              f"{dec.signal:>15s} {dec.action:>18s}")

    suppressed = sum(1 for _, d in decisions if d.action == "auto_suppress")
    reviewed = sum(1 for _, d in decisions if d.action == "analyst_review")
    escalated = sum(1 for _, d in decisions if d.action == "escalate")
    print(f"\n  Total: {len(decisions)}  |  Suppressed: {suppressed}  |  "
          f"Review: {reviewed}  |  Escalated: {escalated}")


def _run_address_change_demo(agent: GeoAgent):
    """Demonstrate the Phase 1 address-change alert flow."""
    from services.alert_service import (
        detect_address_change_and_alert,
        get_pending_alerts,
        complete_alert,
        store_case_result,
    )
    from db import queries

    # Step 1: Pick a customer and simulate address change
    print("\n  Step 1: Finding a customer to simulate address change...")
    customers = queries.get_all_customers(limit=10)
    if not customers:
        print("    No customers found. Run --seed first.")
        return

    # Find a customer whose name has watchlist matches
    target_customer = None
    for cust in customers:
        matches = queries.find_watchlist_matches(cust["name"])
        if matches:
            target_customer = cust
            break

    if not target_customer:
        print("    No customer with watchlist matches found. Skipping demo.")
        return

    print(f"    Customer: {target_customer['name']}")
    print(f"    Current:  {target_customer['current_address']}")
    print(f"    City:     {target_customer['city']}, Country: {target_customer['country']}")

    # Step 2: Change address
    new_city = "Berlin"
    new_country = "DE"
    new_address = "Berlin, Germany"
    print(f"\n  Step 2: Updating address to '{new_address}'...")

    result = detect_address_change_and_alert(
        customer_id=target_customer["customer_id"],
        new_address=new_address,
        new_city=new_city,
        new_country=new_country,
    )

    if not result:
        print("    No address change detected (or customer not found).")
        return

    print(f"    Address changed: {result['address_changed']}")
    print(f"    Watchlist matches: {result['watchlist_matches']}")
    print(f"    Alerts created: {result['alerts_created']}")

    if result["alerts_created"] == 0:
        print("    No alerts to process.")
        return

    # Step 3: Process pending alerts
    print(f"\n  Step 3: Processing {result['alerts_created']} pending alert(s)...")
    pending = get_pending_alerts()
    print(f"    Found {len(pending)} NEW alert(s) in queue.")

    for alert_data in pending:
        if alert_data["alert_id"] not in result.get("alert_ids", []):
            continue

        # Retrieve customer and watchlist details
        customer = queries.get_customer(alert_data["customer_id"])
        watchlist = queries.get_watchlist_entry(alert_data["watchlist_id"])

        if not customer or not watchlist:
            continue

        print(f"\n    Processing alert {alert_data['alert_id'][:8]}...")
        print(f"      Customer: {customer['name']} @ {customer['city']}, {customer['country']}")
        print(f"      Watchlist: {watchlist['name']} @ {watchlist['city']}, {watchlist['country']}")

        # Build OWSAlert from DB records
        ows_alert = OWSAlert(
            alert_id=alert_data["alert_id"],
            customer_name=customer["name"],
            customer_city=customer["city"],
            customer_country=customer["country"],
            watchlist_name=watchlist["name"],
            watchlist_city=watchlist["city"],
            watchlist_country=watchlist["country"],
            dob_match=True,
            rule_triggered="ADDRESS_CHANGE",
            customer_id=customer["customer_id"],
            watchlist_id=watchlist["watchlist_id"],
        )

        # Run through pipeline
        decision = agent.process_alert(ows_alert, verbose=True)
        print("\n" + format_decision_report(decision))

        # Step 4: Update alert status and store case
        complete_alert(alert_data["alert_id"], decision.signal)

        city_pair_key = "|".join(sorted([
            customer["city"].lower() if customer["city"] else "",
            watchlist["city"].lower() if watchlist["city"] else "",
        ]))

        case_id = store_case_result(
            alert_id=alert_data["alert_id"],
            customer_id=customer["customer_id"],
            watchlist_id=watchlist["watchlist_id"],
            customer_city=customer["city"],
            customer_country=customer["country"],
            watchlist_city=watchlist["city"],
            watchlist_country=watchlist["country"],
            feature_vector=decision.feature_vector,
            city_pair_key=city_pair_key,
            risk_score=decision.geo_match_probability,
            final_decision=decision.signal,
        )

        print(f"\n    Alert status updated: {decision.signal} -> "
              f"{'SUPPRESSED' if decision.signal == 'GEO_MISMATCH' else 'ESCALATED' if decision.signal == 'GEO_MATCH' else 'REVIEW'}")
        print(f"    Case stored: {case_id[:8]}...")

    print("\n" + "=" * 70)
    print("  Phase 1 address-change demo complete.")
    print("=" * 70)


def main():
    args = sys.argv[1:]

    if "--csv" in args:
        run_legacy_demo()
    elif "--seed" in args:
        run_db_demo(seed_first=True)
    else:
        run_db_demo(seed_first=False)


if __name__ == "__main__":
    main()
