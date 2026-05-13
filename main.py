"""
GEO False Positive Agent v2.0 — Event Monitor

Production-style entry point that monitors customer address changes,
runs OWS screening, and processes alerts through the GEO Intelligence pipeline.

Usage:
    python main.py                    # Start monitoring loop
    python main.py --seed             # Seed database and exit
    python main.py --simulate 3       # Simulate 3 address changes then monitor
    python main.py --simulate 5 --no-monitor  # Simulate only, no polling
    python main.py --poll-interval 10 # Custom poll interval (seconds)
    python main.py --review           # List pending review cases
    python main.py --label CASE_ID 0  # Label a case as FP (0) or TP (1)
    python main.py --stats            # Show suppression rates and rule distribution
"""

import argparse
import os
import sys

# On Windows, stdout/stderr default to cp1252 when redirected to a file.
# Box-drawing characters (═, ─) used in the monitor output are not in cp1252,
# so we force UTF-8 on both streams before any output is written.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(__file__))

from utils.logging_config import setup_logging


def main():
    setup_logging()

    parser = argparse.ArgumentParser(
        description="GEO False Positive Agent — Sanctions Screening Monitor"
    )
    parser.add_argument(
        "--seed", action="store_true",
        help="Seed the database with synthetic data and exit",
    )
    parser.add_argument(
        "--simulate", type=int, default=0, metavar="N",
        help="Simulate N random address changes before monitoring",
    )
    parser.add_argument(
        "--poll-interval", type=float, default=5.0, metavar="SECONDS",
        help="Seconds between monitor polls (default: 5.0)",
    )
    parser.add_argument(
        "--no-monitor", action="store_true",
        help="Process simulated changes immediately without starting poll loop",
    )
    parser.add_argument(
        "--review", action="store_true",
        help="List pending review cases and exit",
    )
    parser.add_argument(
        "--label", nargs=2, metavar=("CASE_ID", "LABEL"),
        help="Label a case: --label CASE_ID 0|1 (0=FP, 1=TP)",
    )
    parser.add_argument(
        "--stats", action="store_true",
        help="Show suppression rates and rule distribution",
    )
    args = parser.parse_args()

    # ── Banner ────────────────────────────────────────────────────
    print()
    print("\u2550" * 55)
    print("  GEO FALSE POSITIVE AGENT v2.0")

    # ── Seed mode ─────────────────────────────────────────────────
    if args.seed:
        print("  Mode: Database Seeding")
        print("\u2550" * 55)
        from db.seed_data import seed_all
        seed_all()
        return

    # ── Review mode ─────────────────────────────────────────────
    if args.review:
        print("  Mode: Analyst Review")
        print("\u2550" * 55)
        from services.analyst import print_pending_reviews
        print_pending_reviews()
        return

    # ── Label mode ──────────────────────────────────────────────
    if args.label:
        print("  Mode: Case Labelling")
        print("\u2550" * 55)
        case_id, label_str = args.label
        try:
            label = int(label_str)
        except ValueError:
            print(f"\n  ERROR: Label must be 0 (FP) or 1 (TP), got '{label_str}'")
            return
        from services.analyst import submit_label
        success = submit_label(case_id, label)
        if success:
            label_name = "FALSE POSITIVE" if label == 0 else "TRUE POSITIVE"
            print(f"\n  Case {case_id} labelled as {label_name}")
            print("  This case is now available to N-07 case memory.\n")
        else:
            print(f"\n  Failed to label case {case_id}. Check the case ID is valid and not already labelled.\n")
        return

    # ── Stats mode ──────────────────────────────────────────────
    if args.stats:
        print("  Mode: Statistics")
        print("\u2550" * 55)
        from services.metrics import print_stats_report
        print_stats_report()
        return

    # ── Verify database ──────────────────────────────────────────
    print("  Monitoring customer address changes...")
    print("\u2550" * 55)

    from db.connection import test_connection
    if not test_connection():
        print("\n  ERROR: Cannot connect to PostgreSQL database.")
        print("  Make sure the database 'geo_screening_system' exists and is running.")
        print("  Run: python main.py --seed  to create and seed the database.")
        return

    # ── Initialize components ────────────────────────────────────
    print("\n  Initializing components...")

    from agents.geo_agent import GeoAgent
    from ows.engine import OWSEngine
    from services.monitor import AddressChangeMonitor
    from services.simulator import AddressChangeSimulator

    # Initialize GEO Agent (unchanged pipeline)
    geo_agent = GeoAgent(use_db=True)
    print(f"    GEO Agent      : ready ({geo_agent.memory.size} historical cases)")
    print(f"    ML Model       : {'loaded' if geo_agent.model else 'NOT loaded (heuristic mode)'}")

    # Initialize OWS Engine
    ows_engine = OWSEngine()
    ows_engine.init_from_db()
    print(f"    OWS Engine     : ready ({ows_engine.rule_count} rules)")

    # Initialize Monitor
    monitor = AddressChangeMonitor(
        ows_engine=ows_engine,
        geo_agent=geo_agent,
        poll_interval=args.poll_interval,
    )

    # ── Simulate address changes ─────────────────────────────────
    if args.simulate > 0:
        print(f"\n  Simulating {args.simulate} address change(s)...")
        simulator = AddressChangeSimulator()
        changed = simulator.simulate_random_changes(n=args.simulate)
        print(f"  {len(changed)} address change(s) created.\n")

        if args.no_monitor:
            # Process immediately without polling
            from db.queries import poll_address_changes
            pending = poll_address_changes(limit=50)
            for customer in pending:
                monitor.process_single(customer)
            print("\n  All simulated changes processed.")
            return

    # ── Start monitoring loop ────────────────────────────────────
    print()
    monitor.start()


if __name__ == "__main__":
    main()
