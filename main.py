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
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))


def main():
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
