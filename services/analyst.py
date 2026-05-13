"""
Analyst Feedback Service

Allows analysts to review UNCERTAIN cases and label them as FP (0) or TP (1).
Setting analyst_label immediately makes the case available to N-07 memory
(get_historical_cases_for_memory already filters on analyst_label IS NOT NULL).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db import queries
from utils.logging_config import get_logger

logger = get_logger(__name__)


def list_pending_reviews(limit: int = 50) -> list[dict]:
    """Return cases awaiting analyst review."""
    return queries.get_pending_review_cases(limit=limit)


def submit_label(case_id: str, label: int, feedback: str = "") -> bool:
    """
    Label a case as FP (0) or TP (1).

    Once labelled, the case becomes available to N-07 case memory
    for future alert processing.
    """
    if label not in (0, 1):
        logger.error("Invalid label %s — must be 0 (FP) or 1 (TP)", label)
        return False

    updated = queries.update_case_label(case_id, label, feedback)
    if updated:
        label_str = "FALSE POSITIVE" if label == 0 else "TRUE POSITIVE"
        logger.info("Case %s labelled as %s", case_id, label_str)
    else:
        logger.warning("Case %s not found or already labelled", case_id)
    return updated


def get_review_summary() -> dict:
    """Get statistics on review pipeline status."""
    return queries.get_review_stats()


def print_pending_reviews():
    """Print pending review cases in a formatted table."""
    cases = list_pending_reviews()
    if not cases:
        print("\n  No pending review cases.\n")
        return

    print(f"\n  Pending Review Cases ({len(cases)})")
    print("  " + "-" * 90)
    print(f"  {'Case ID':38s} {'Risk':6s} {'Customer':20s} {'Watchlist':20s} {'Created'}")
    print("  " + "-" * 90)

    for case in cases:
        print(
            f"  {case['case_id']:38s} "
            f"{case['risk_score']:.4f} "
            f"{case['customer_city']}, {case['customer_country']:13s} "
            f"{case['watchlist_city']}, {case['watchlist_country']:13s} "
            f"{case['created_at'][:19]}"
        )

    print("  " + "-" * 90)
    stats = get_review_summary()
    print(f"\n  Summary: {stats['pending_reviews']} pending | "
          f"{stats['labelled_fp']} FP | {stats['labelled_tp']} TP | "
          f"{stats['total_cases']} total cases\n")
