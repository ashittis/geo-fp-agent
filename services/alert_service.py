"""
Alert Service

Phase 1 alert triggering mechanism:
  - Detects customer address changes
  - Creates alert records in PostgreSQL
  - Polls for NEW alerts and dispatches to Geo Agent pipeline
  - Updates alert status and stores results in historical_cases
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db import queries


def detect_address_change_and_alert(
    customer_id: str,
    new_address: str,
    new_city: str,
    new_country: str,
) -> dict | None:
    """
    Update a customer's address. If it changed, create an alert.

    Returns alert info dict if alert was created, None if no change.
    """
    # Get current customer state
    customer = queries.get_customer(customer_id)
    if not customer:
        return None

    old_address = customer["current_address"]

    # Check if address actually changed
    if old_address and old_address.strip().lower() == new_address.strip().lower():
        return None

    # Update the customer record (moves current_address to previous_address)
    updated = queries.update_customer_address(
        customer_id, new_address, new_city, new_country
    )
    if not updated:
        return None

    # Find watchlist matches for this customer
    watchlist_matches = queries.find_watchlist_matches(customer["name"])

    if not watchlist_matches:
        # No watchlist match — no alert needed
        return {
            "customer_id": customer_id,
            "address_changed": True,
            "alerts_created": 0,
            "watchlist_matches": 0,
        }

    # Create an alert for each watchlist match
    alert_ids = []
    for wl in watchlist_matches:
        alert_id = queries.create_alert(
            customer_id=customer_id,
            watchlist_id=wl["watchlist_id"],
            reason="ADDRESS_CHANGE",
        )
        alert_ids.append(alert_id)

    return {
        "customer_id": customer_id,
        "address_changed": True,
        "old_address": old_address,
        "new_address": new_address,
        "alerts_created": len(alert_ids),
        "alert_ids": alert_ids,
        "watchlist_matches": len(watchlist_matches),
    }


def get_pending_alerts() -> list[dict]:
    """Fetch all alerts with status = 'NEW'."""
    return queries.get_new_alerts()


def complete_alert(alert_id: str, decision_signal: str):
    """Update alert status based on pipeline decision signal and record audit trail."""
    status_map = {
        "GEO_MISMATCH": "SUPPRESSED",
        "UNCERTAIN": "REVIEW",
        "GEO_MATCH": "ESCALATED",
    }
    new_status = status_map.get(decision_signal, "REVIEW")
    queries.update_alert_status(alert_id, new_status)
    queries.record_status_transition(
        alert_id=alert_id,
        old_status="NEW",
        new_status=new_status,
        reason=f"GEO pipeline decision: {decision_signal}",
    )


def store_case_result(
    alert_id: str,
    customer_id: str,
    watchlist_id: str,
    customer_city: str,
    customer_country: str,
    watchlist_city: str,
    watchlist_country: str,
    feature_vector: list[float],
    city_pair_key: str,
    risk_score: float,
    final_decision: str,
    analyst_label: int = None,
) -> str:
    """Store the pipeline result in historical_cases. Returns case_id."""
    return queries.insert_historical_case(
        alert_id=alert_id,
        customer_id=customer_id,
        watchlist_id=watchlist_id,
        customer_city=customer_city,
        customer_country=customer_country,
        watchlist_city=watchlist_city,
        watchlist_country=watchlist_country,
        feature_vector=feature_vector,
        city_pair_key=city_pair_key,
        risk_score=risk_score,
        final_decision=final_decision,
        analyst_label=analyst_label,
    )
