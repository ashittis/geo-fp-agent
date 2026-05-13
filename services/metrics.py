"""
Metrics Service

Provides suppression rates, rule distribution, and review pipeline statistics.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db import queries


def get_stats() -> dict:
    """Gather all metrics into a single dict."""
    suppression = queries.get_suppression_rate()
    rules = queries.get_rule_distribution()
    review = queries.get_review_stats()
    return {
        "suppression": suppression,
        "rule_distribution": rules,
        "review": review,
    }


def print_stats_report():
    """Print a formatted statistics report."""
    stats = get_stats()
    s = stats["suppression"]
    r = stats["review"]

    print(f"\n  Alert Statistics")
    print("  " + "-" * 50)
    print(f"  Total alerts      : {s['total_alerts']}")
    print(f"  Suppressed        : {s['suppressed']} ({s['suppression_rate']:.1%})")
    print(f"  Review            : {s['review']}")
    print(f"  Escalated         : {s['escalated']} ({s['escalation_rate']:.1%})")
    print(f"  New (unprocessed) : {s['new']}")

    print(f"\n  OWS Rule Distribution")
    print("  " + "-" * 50)
    print(f"  {'Rule Code':12s} {'Count':>8s} {'Bar'}")
    print("  " + "-" * 50)
    for rule in stats["rule_distribution"]:
        bar = "#" * min(rule["count"], 40)
        print(f"  {rule['rule_code']:12s} {rule['count']:8d} {bar}")

    print(f"\n  Review Pipeline")
    print("  " + "-" * 50)
    print(f"  Pending reviews   : {r['pending_reviews']}")
    print(f"  Labelled FP       : {r['labelled_fp']}")
    print(f"  Labelled TP       : {r['labelled_tp']}")
    print(f"  Total cases       : {r['total_cases']}")
    print()
