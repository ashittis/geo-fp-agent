"""Stats and rule distribution routes."""

from fastapi import APIRouter
from db import queries

router = APIRouter()

RULE_DESCRIPTIONS = {
    "I050": "Name + Place + DOB",
    "I040": "Name + Place + YOB",
    "I030": "Name + Place + DOB tolerance",
    "I020": "Name + Place + YOB conflict",
    "I010": "Name + Place",
    "E030": "Entity Name + City + Country",
    "E020": "Entity Name + City",
    "E010": "Entity Name + Country",
    "IR001": "Residency country risk",
    "IN001": "Nationality country risk",
    "IR101": "CTRP city risk",
}

RULE_FAMILIES = {
    "I050": "ISAN", "I040": "ISAN", "I030": "ISAN", "I020": "ISAN", "I010": "ISAN",
    "E030": "ESAN", "E020": "ESAN", "E010": "ESAN",
    "IR001": "COUNTRY_RISK", "IN001": "COUNTRY_RISK", "IR101": "COUNTRY_RISK",
}


@router.get("/health")
def health():
    try:
        from db.connection import get_cursor
        with get_cursor() as cur:
            cur.execute("SELECT 1")
        db_ok = True
    except Exception:
        db_ok = False

    import os
    model_ok = os.path.exists("models/xgboost_geo_model.pkl")

    try:
        cases = queries.get_review_stats().get("total_cases", 0)
    except Exception:
        cases = 0

    return {
        "status": "ok",
        "db_connected": db_ok,
        "model_loaded": model_ok,
        "ows_rules": 11,
        "historical_cases": cases,
    }


@router.get("/stats")
def get_stats():
    try:
        suppression = queries.get_suppression_rate()
        rule_dist_raw = queries.get_rule_distribution()
        review = queries.get_review_stats()

        rule_distribution = [
            {
                "rule_code": r["rule_code"],
                "count": r["count"],
                "rule_family": RULE_FAMILIES.get(r["rule_code"], "UNKNOWN"),
                "description": RULE_DESCRIPTIONS.get(r["rule_code"], r["rule_code"]),
            }
            for r in rule_dist_raw
        ]

        return {
            "suppression": suppression,
            "rule_distribution": rule_distribution,
            "review": review,
        }
    except Exception as e:
        return {"error": str(e), "suppression": {}, "rule_distribution": [], "review": {}}


@router.get("/rules/distribution")
def get_rule_distribution():
    try:
        raw = queries.get_rule_distribution()
        return [
            {
                "rule_code": r["rule_code"],
                "count": r["count"],
                "rule_family": RULE_FAMILIES.get(r["rule_code"], "UNKNOWN"),
                "description": RULE_DESCRIPTIONS.get(r["rule_code"], r["rule_code"]),
            }
            for r in raw
        ]
    except Exception as e:
        return []


@router.get("/events/recent")
def get_recent_events():
    """Return last 30 processed alerts as geo_pipeline_complete event objects."""
    try:
        from db.connection import get_cursor
        with get_cursor() as cur:
            cur.execute("""
                SELECT
                    a.alert_id, a.rule_code, a.rule_family, a.match_score,
                    a.status, a.created_at, a.customer_id,
                    c.name AS customer_name, c.city AS customer_city,
                    c.country AS customer_country,
                    c.previous_city, c.previous_country,
                    w.name AS watchlist_name, w.city AS watchlist_city,
                    w.country AS watchlist_country,
                    hc.distance_km, hc.risk_score, hc.final_decision,
                    hc.ctrp_triggered, hc.diaspora_probability,
                    hc.historical_fp_similarity, hc.case_id
                FROM alerts a
                JOIN customers c ON a.customer_id = c.customer_id
                LEFT JOIN watchlist w ON a.watchlist_id = w.watchlist_id
                LEFT JOIN historical_cases hc ON a.alert_id = hc.alert_id
                WHERE a.status IN ('SUPPRESSED', 'REVIEW', 'ESCALATED')
                ORDER BY a.created_at DESC
                LIMIT 30
            """)
            rows = cur.fetchall()

        events = []
        seen_customers = {}

        for i, row in enumerate(rows):
            cid = str(row["customer_id"])
            ts = row["created_at"].strftime("%Y-%m-%dT%H:%M:%S") if row["created_at"] else ""

            # Emit one address_change_detected per customer (first time seen)
            if cid not in seen_customers and row["previous_city"]:
                seen_customers[cid] = True
                events.append({
                    "type": "address_change_detected",
                    "customer_id": cid,
                    "customer_name": row["customer_name"] or "",
                    "old_city": row["previous_city"] or "",
                    "old_country": row["previous_country"] or "",
                    "new_city": row["customer_city"] or "",
                    "new_country": row["customer_country"] or "",
                    "timestamp": ts,
                    "_historical": True,
                })

            status = row["status"] or "SUPPRESSED"
            decision_map = {"SUPPRESSED": "SUPPRESS", "REVIEW": "REVIEW", "ESCALATED": "ESCALATE"}
            signal_map = {"SUPPRESSED": "GEO_MISMATCH", "REVIEW": "GEO_UNCERTAIN", "ESCALATED": "GEO_MATCH"}

            events.append({
                "type": "geo_pipeline_complete",
                "alert_id": str(row["alert_id"]),
                "alert_index": 1,
                "alert_total": 1,
                "customer_name": row["customer_name"] or "",
                "customer_city": row["customer_city"] or "",
                "customer_country": row["customer_country"] or "",
                "watchlist_name": row["watchlist_name"] or "",
                "watchlist_city": row["watchlist_city"] or "",
                "watchlist_country": row["watchlist_country"] or "",
                "rule_code": row["rule_code"] or "",
                "rule_family": row["rule_family"] or RULE_FAMILIES.get(row["rule_code"] or "", ""),
                "match_score": float(row["match_score"] or 0),
                "distance_km": float(row["distance_km"] or 0),
                "geo_match_probability": float(row["risk_score"] or 0),
                "signal": signal_map.get(status, "GEO_MISMATCH"),
                "action": decision_map.get(status, "SUPPRESS"),
                "status": status,
                "timestamp": ts,
                "_historical": True,
            })

        return events
    except Exception as e:
        return []
