"""
GEO Location Agent -- Demo Pipeline

Simulates OWS alerts and processes them through the full
Geo Agent pipeline, demonstrating end-to-end functionality.
"""

import os
import sys

# Ensure imports work from project root
sys.path.insert(0, os.path.dirname(__file__))

from agents.geo_agent import GeoAgent, OWSAlert
from modules.decision_engine import format_decision_report


def main():
    print("=" * 70)
    print("  GEO LOCATION AGENT -- False Positive Reduction Pipeline")
    print("  Post-OWS Geographic Analysis System")
    print("=" * 70)

    # Initialize the Geo Agent
    print("\nInitializing Geo Agent...")
    agent = GeoAgent()
    print(f"  Historical memory: {agent.memory.size} cases loaded")
    print(f"  ML model: {'loaded' if agent.model else 'NOT loaded (using heuristic)'}")

    # --- TEST CASE 1: Classic false positive (from claude.md worked example) ---
    print("\n" + "-" * 70)
    print("  TEST CASE 1: Ahmed Khan -- Mumbai vs Kabul (Expected: FP)")
    print("-" * 70)

    alert1 = OWSAlert(
        alert_id="GEO-2024-00847",
        customer_name="Ahmed Khan",
        customer_city="Mumbai",
        customer_country="India",
        watchlist_name="Ahmed Khan",
        watchlist_city="Kabul",
        watchlist_country="Afghanistan",
        dob_match=True,
        rule_triggered="I050",
    )

    decision1 = agent.process_alert(alert1, verbose=True)
    print("\n" + format_decision_report(decision1))

    # --- TEST CASE 2: Likely true match (same city, same country) ---
    print("\n" + "-" * 70)
    print("  TEST CASE 2: Mohammed Ali -- Dubai vs Dubai (Expected: Match)")
    print("-" * 70)

    alert2 = OWSAlert(
        alert_id="GEO-2024-00848",
        customer_name="Mohammed Ali",
        customer_city="Dubai",
        customer_country="UAE",
        watchlist_name="Mohammed Ali",
        watchlist_city="Dubai",
        watchlist_country="UAE",
        dob_match=True,
        rule_triggered="I030",
    )

    decision2 = agent.process_alert(alert2, verbose=True)
    print("\n" + format_decision_report(decision2))

    # --- TEST CASE 3: CTRP escalation (sanctions location) ---
    print("\n" + "-" * 70)
    print("  TEST CASE 3: Wei Zhang -- London vs Pyongyang (Expected: Uncertain/Escalate)")
    print("-" * 70)

    alert3 = OWSAlert(
        alert_id="GEO-2024-00849",
        customer_name="Wei Zhang",
        customer_city="London",
        customer_country="UK",
        watchlist_name="Wei Zhang",
        watchlist_city="Pyongyang",
        watchlist_country="North Korea",
        dob_match=True,
        rule_triggered="I050",
    )

    decision3 = agent.process_alert(alert3, verbose=True)
    print("\n" + format_decision_report(decision3))

    # --- TEST CASE 4: Diaspora corridor (Syrian in Germany) ---
    print("\n" + "-" * 70)
    print("  TEST CASE 4: Fatima Al-Hassan -- Berlin vs Damascus (Expected: Uncertain)")
    print("-" * 70)

    alert4 = OWSAlert(
        alert_id="GEO-2024-00850",
        customer_name="Fatima Al-Hassan",
        customer_city="Berlin",
        customer_country="Germany",
        watchlist_name="Fatima Al-Hassan",
        watchlist_city="Damascus",
        watchlist_country="Syria",
        dob_match=True,
        rule_triggered="I050",
    )

    decision4 = agent.process_alert(alert4, verbose=True)
    print("\n" + format_decision_report(decision4))

    # --- TEST CASE 5: Border proximity (Strasbourg vs Kehl) ---
    print("\n" + "-" * 70)
    print("  TEST CASE 5: Hans Mueller -- Strasbourg vs Kehl (Expected: Match/Uncertain)")
    print("-" * 70)

    alert5 = OWSAlert(
        alert_id="GEO-2024-00851",
        customer_name="Hans Mueller",
        customer_city="Strasbourg",
        customer_country="France",
        watchlist_name="Hans Mueller",
        watchlist_city="Kehl",
        watchlist_country="Germany",
        dob_match=True,
        rule_triggered="I030",
    )

    decision5 = agent.process_alert(alert5, verbose=True)
    print("\n" + format_decision_report(decision5))

    # --- SUMMARY ---
    print("\n" + "=" * 70)
    print("  PIPELINE SUMMARY")
    print("=" * 70)
    decisions = [
        ("Ahmed Khan (Mumbai<->Kabul)", decision1),
        ("Mohammed Ali (Dubai<->Dubai)", decision2),
        ("Wei Zhang (London<->Pyongyang)", decision3),
        ("Fatima Al-Hassan (Berlin<->Damascus)", decision4),
        ("Hans Mueller (Strasbourg<->Kehl)", decision5),
    ]

    print(f"\n  {'Alert':45s} {'Prob':>8s} {'Signal':>15s} {'Action':>18s}")
    print(f"  {'-'*45} {'-'*8} {'-'*15} {'-'*18}")
    for name, dec in decisions:
        print(f"  {name:45s} {dec.geo_match_probability:>8.4f} "
              f"{dec.signal:>15s} {dec.action:>18s}")

    print(f"\n  Total alerts processed: {len(decisions)}")
    suppressed = sum(1 for _, d in decisions if d.action == "auto_suppress")
    reviewed = sum(1 for _, d in decisions if d.action == "analyst_review")
    escalated = sum(1 for _, d in decisions if d.action == "escalate")
    print(f"  Auto-suppressed: {suppressed}")
    print(f"  Analyst review:  {reviewed}")
    print(f"  Escalated:       {escalated}")
    print("=" * 70)


if __name__ == "__main__":
    main()
