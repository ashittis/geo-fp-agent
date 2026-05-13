"""Alert list and detail routes."""

from fastapi import APIRouter, Query
from db import queries
from db.connection import get_cursor

router = APIRouter()


def _serialize(v):
    """Convert dates/decimals to JSON-safe types."""
    if hasattr(v, 'isoformat'):
        return v.isoformat()
    return v


def _get_alerts_with_names(status=None, rule_family=None, rule_code=None,
                            limit=50, offset=0):
    """Fetch alerts joined with customer and watchlist names."""
    conditions = []
    params = []

    if status and status != "ALL":
        conditions.append("a.status = %s")
        params.append(status)
    if rule_family and rule_family != "ALL":
        conditions.append("a.rule_family = %s")
        params.append(rule_family)
    if rule_code:
        conditions.append("a.rule_code = %s")
        params.append(rule_code)

    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    params += [limit, offset]

    with get_cursor() as cur:
        cur.execute(
            f"""
            SELECT a.alert_id, a.status, a.rule_family, a.rule_code, a.match_score,
                   a.created_at, a.customer_id, a.watchlist_id, a.alert_reason,
                   c.name AS customer_name, c.city AS customer_city, c.country AS customer_country,
                   c.previous_city, c.previous_country,
                   w.name AS watchlist_name, w.city AS watchlist_city, w.country AS watchlist_country
            FROM alerts a
            LEFT JOIN customers c ON a.customer_id = c.customer_id
            LEFT JOIN watchlist w ON a.watchlist_id = w.watchlist_id
            {where}
            ORDER BY a.created_at DESC
            LIMIT %s OFFSET %s
            """,
            params,
        )
        rows = cur.fetchall()

    result = []
    for r in rows:
        result.append({
            "alert_id": str(r[0]),
            "status": r[1],
            "rule_family": r[2],
            "rule_code": r[3],
            "match_score": float(r[4]) if r[4] is not None else None,
            "created_at": _serialize(r[5]),
            "customer_id": str(r[6]) if r[6] else None,
            "watchlist_id": str(r[7]) if r[7] else None,
            "alert_reason": r[8],
            "customer": {
                "name": r[9] or "",
                "city": r[10] or "",
                "country": r[11] or "",
                "previous_city": r[12] or "",
                "previous_country": r[13] or "",
            },
            "watchlist": {
                "name": r[14] or "",
                "city": r[15] or "",
                "country": r[16] or "",
            },
        })
    return result


def _get_alert_count(status=None, rule_family=None):
    conditions = []
    params = []
    if status and status != "ALL":
        conditions.append("status = %s")
        params.append(status)
    if rule_family and rule_family != "ALL":
        conditions.append("rule_family = %s")
        params.append(rule_family)
    where = ("WHERE " + " AND ".join(conditions)) if conditions else ""
    with get_cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM alerts {where}", params)
        return cur.fetchone()[0]


@router.get("/alerts")
def list_alerts(
    status: str = Query(default="ALL"),
    rule_family: str = Query(default="ALL"),
    rule_code: str = Query(default=None),
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0),
):
    try:
        items = _get_alerts_with_names(status, rule_family, rule_code, limit, offset)
        total = _get_alert_count(status, rule_family)
        return {"items": items, "total": total, "limit": limit, "offset": offset}
    except Exception as e:
        return {"items": [], "total": 0, "limit": limit, "offset": offset, "error": str(e)}


@router.get("/alerts/{alert_id}")
def get_alert_detail(alert_id: str):
    try:
        with get_cursor() as cur:
            # Alert + customer + watchlist
            cur.execute(
                """
                SELECT a.alert_id, a.status, a.rule_family, a.rule_code, a.match_score,
                       a.created_at, a.match_fields,
                       c.customer_id, c.name, c.city, c.country, c.dob, c.nationality,
                       c.previous_city, c.previous_country,
                       w.watchlist_id, w.name, w.city, w.country, w.dob AS wdob,
                       w.entity_type, w.list_source, w.sanction_type, w.risk_level
                FROM alerts a
                LEFT JOIN customers c ON a.customer_id = c.customer_id
                LEFT JOIN watchlist w ON a.watchlist_id = w.watchlist_id
                WHERE a.alert_id = %s
                """,
                (alert_id,),
            )
            row = cur.fetchone()
            if not row:
                return {"error": "Alert not found"}

            # Historical case (feature vector + decision)
            cur.execute(
                """
                SELECT hc.case_id, hc.risk_score, hc.final_decision, hc.analyst_label,
                       hc.distance_km, hc.distance_norm, hc.country_match, hc.city_match,
                       hc.region_match, hc.diaspora_probability, hc.ctrp_triggered,
                       hc.historical_fp_similarity, hc.address_similarity,
                       hc.border_proximity, hc.metro_cluster_match,
                       hc.customer_city, hc.customer_country, hc.watchlist_city, hc.watchlist_country,
                       hc.city_pair_key,
                       COALESCE(hc.street_similarity, 0.0), COALESCE(hc.postal_match, 0.0)
                FROM historical_cases hc
                WHERE hc.alert_id = %s
                LIMIT 1
                """,
                (alert_id,),
            )
            hc = cur.fetchone()

        # ── customer and watchlist coordinates for map ──────────────────
        customer_coord = None
        watchlist_coord = None

        if row[9] and row[10]:  # customer city/country
            customer_coord = queries.get_city_coordinates(row[9], row[10])
        if row[17] and row[18]:  # watchlist city/country
            watchlist_coord = queries.get_city_coordinates(row[17], row[18])

        feature_vector = None
        shap_contributions = None
        pipeline_summary = None

        if hc:
            feature_vector = [
                float(hc[4] or 0),   # distance_km
                float(hc[5] or 0),   # distance_norm
                int(hc[6] or 0),     # country_match
                int(hc[7] or 0),     # city_match
                int(hc[8] or 0),     # region_match
                float(hc[9] or 0),   # diaspora_probability
                int(hc[10] or 0),    # ctrp_triggered
                float(hc[11] or 0),  # historical_fp_similarity
                float(hc[12] or 0),  # address_similarity
                int(hc[13] or 0),    # border_proximity
                int(hc[14] or 0),    # metro_cluster_match
                float(hc[20] or 0),  # street_similarity
                float(hc[21] or 0),  # postal_match
            ]

            # Approximate SHAP from feature vector values
            shap_contributions = _approximate_shap(feature_vector, float(hc[1] or 0.5))

            pipeline_summary = {
                "customer_city": hc[15],
                "customer_country": hc[16],
                "watchlist_city": hc[17],
                "watchlist_country": hc[18],
                "city_pair_key": hc[19],
            }

        return {
            "alert_id": str(row[0]),
            "status": row[1],
            "rule_family": row[2],
            "rule_code": row[3],
            "match_score": float(row[4]) if row[4] is not None else None,
            "created_at": _serialize(row[5]),
            "match_fields": row[6],
            "customer": {
                "customer_id": str(row[7]) if row[7] else None,
                "name": row[8] or "",
                "city": row[9] or "",
                "country": row[10] or "",
                "dob": _serialize(row[11]),
                "nationality": row[12] or "",
                "previous_city": row[13] or "",
                "previous_country": row[14] or "",
                "lat": customer_coord["lat"] if customer_coord else None,
                "lon": customer_coord["lon"] if customer_coord else None,
            },
            "watchlist": {
                "watchlist_id": str(row[15]) if row[15] else None,
                "name": row[16] or "",
                "city": row[17] or "",
                "country": row[18] or "",
                "dob": _serialize(row[19]),
                "entity_type": row[20] or "INDIVIDUAL",
                "list_source": row[21] or "",
                "sanction_type": row[22] or "",
                "risk_level": row[23] or "",
                "lat": watchlist_coord["lat"] if watchlist_coord else None,
                "lon": watchlist_coord["lon"] if watchlist_coord else None,
            },
            "case": {
                "case_id": str(hc[0]) if hc else None,
                "risk_score": float(hc[1]) if hc else None,
                "final_decision": hc[2] if hc else None,
                "analyst_label": hc[3] if hc else None,
            } if hc else None,
            "feature_vector": feature_vector,
            "shap_contributions": shap_contributions,
            "pipeline_summary": pipeline_summary,
        }
    except Exception as e:
        import traceback
        return {"error": str(e), "trace": traceback.format_exc()}


def _approximate_shap(fv: list[float], prob: float) -> dict:
    """
    Approximate SHAP values from the 11D feature vector.
    Uses heuristic weights derived from model feature importances.
    Positive = pushes toward TRUE MATCH, negative = toward FALSE POSITIVE.
    """
    feature_names = [
        "distance_km", "distance_norm", "country_match", "city_match", "region_match",
        "diaspora_probability", "ctrp_triggered", "historical_fp_similarity",
        "address_similarity", "border_proximity", "metro_cluster_match",
    ]

    # Heuristic importance weights (from XGBoost training patterns)
    weights = [0.22, 0.10, 0.18, 0.14, 0.08, 0.05, 0.12, 0.08, 0.06, 0.04, 0.03]

    # Sign logic: high distance = negative (FP), high country/city match = positive (TP)
    # high diaspora = negative (FP), ctrp = positive (TP), high hist_fp_sim = negative (FP)
    sign_map = [-1, -1, +1, +1, +1, -1, +1, -1, -1, +1, +1]

    # Normalise feature values to [-1, 1] range
    def normalise(idx, val):
        if idx == 0:   return min(val / 5000.0, 1.0)      # distance_km max 5000
        if idx == 1:   return min(val, 1.0)                # distance_norm
        return float(val)                                   # binary/0-1 already

    shap = {}
    for i, name in enumerate(feature_names):
        norm_val = normalise(i, fv[i])
        contribution = sign_map[i] * weights[i] * norm_val
        shap[name] = round(contribution, 4)

    return shap
