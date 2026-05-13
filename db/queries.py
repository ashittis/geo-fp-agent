"""
Database Query Module

Parameterised query functions for all tables in geo_screening_system.
"""

import hashlib
import json
import uuid
from datetime import datetime

from .connection import get_cursor


def _compute_addr_hash(city: str, country: str, street: str = None,
                       house_or_building: str = None, flat_or_apt_num: str = None,
                       district: str = None, state_or_province: str = None,
                       postal_code: str = None) -> str:
    """Compute MD5 hash of all address fields. Any field change yields a new hash."""
    raw = json.dumps(
        [city, country, street, house_or_building, flat_or_apt_num,
         district, state_or_province, postal_code],
        sort_keys=True, default=str
    )
    return hashlib.md5(raw.encode()).hexdigest()


# ── Customers ──────────────────────────────────────────────────────

def get_customer(customer_id: str) -> dict | None:
    with get_cursor() as cur:
        cur.execute(
            "SELECT customer_id, name, dob, nationality, current_address, "
            "previous_address, city, country, address_last_updated, risk_profile, "
            "yob, previous_city, previous_country, "
            "address_change_detected_at, address_change_processed, "
            "flat_or_apt_num, house_or_building, street, district, "
            "state_or_province, postal_code, addr_hash "
            "FROM customers WHERE customer_id = %s",
            (customer_id,),
        )
        row = cur.fetchone()
        if not row:
            return None
        return {
            "customer_id": str(row[0]),
            "name": row[1],
            "dob": row[2],
            "nationality": row[3],
            "current_address": row[4],
            "previous_address": row[5],
            "city": row[6],
            "country": row[7],
            "address_last_updated": row[8],
            "risk_profile": row[9],
            "yob": row[10],
            "previous_city": row[11],
            "previous_country": row[12],
            "address_change_detected_at": row[13],
            "address_change_processed": row[14],
            "flat_or_apt_num": row[15],
            "house_or_building": row[16],
            "street": row[17],
            "district": row[18],
            "state_or_province": row[19],
            "postal_code": row[20],
            "addr_hash": row[21],
        }


def update_customer_address(customer_id: str, new_address: str,
                            new_city: str, new_country: str,
                            street: str = None, house_or_building: str = None,
                            flat_or_apt_num: str = None, district: str = None,
                            state_or_province: str = None,
                            postal_code: str = None) -> dict | None:
    """Update customer address, storing old address in previous_address.
    Computes addr_hash from all address fields — any change (including house
    number) triggers OWS screening via address_change_detected_at.
    Returns the customer record with both old and new address."""
    customer = get_customer(customer_id)
    if not customer:
        return None

    old_address = customer["current_address"]
    old_hash = customer.get("addr_hash")

    new_hash = _compute_addr_hash(
        new_city, new_country, street, house_or_building,
        flat_or_apt_num, district, state_or_province, postal_code
    )

    # Only trigger screening if something actually changed
    address_changed = (new_hash != old_hash)

    with get_cursor() as cur:
        cur.execute(
            "UPDATE customers SET "
            "previous_address = current_address, "
            "previous_city = city, "
            "previous_country = country, "
            "current_address = %s, "
            "city = %s, "
            "country = %s, "
            "street = %s, "
            "house_or_building = %s, "
            "flat_or_apt_num = %s, "
            "district = %s, "
            "state_or_province = %s, "
            "postal_code = %s, "
            "addr_hash = %s, "
            "address_last_updated = NOW(), "
            "address_change_detected_at = CASE WHEN %s THEN NOW() "
            "    ELSE address_change_detected_at END, "
            "address_change_processed = CASE WHEN %s THEN FALSE "
            "    ELSE address_change_processed END "
            "WHERE customer_id = %s",
            (
                new_address, new_city, new_country,
                street, house_or_building, flat_or_apt_num,
                district, state_or_province, postal_code,
                new_hash,
                address_changed, address_changed,
                customer_id,
            ),
        )

    updated = get_customer(customer_id)
    if updated:
        updated["old_address"] = old_address
    return updated


def get_all_customers(limit: int = 100, offset: int = 0) -> list[dict]:
    with get_cursor() as cur:
        cur.execute(
            "SELECT customer_id, name, dob, nationality, current_address, "
            "previous_address, city, country, address_last_updated, risk_profile, "
            "yob, previous_city, previous_country "
            "FROM customers ORDER BY name LIMIT %s OFFSET %s",
            (limit, offset),
        )
        rows = cur.fetchall()
        return [
            {
                "customer_id": str(r[0]), "name": r[1], "dob": r[2],
                "nationality": r[3], "current_address": r[4],
                "previous_address": r[5], "city": r[6], "country": r[7],
                "address_last_updated": r[8], "risk_profile": r[9],
                "yob": r[10], "previous_city": r[11], "previous_country": r[12],
            }
            for r in rows
        ]


# ── Watchlist ──────────────────────────────────────────────────────

def get_watchlist_entry(watchlist_id: str) -> dict | None:
    with get_cursor() as cur:
        cur.execute(
            "SELECT watchlist_id, name, aliases, dob, city, country, "
            "sanction_type, risk_level, ctrp_flag, yob, entity_type, list_source, "
            "wtchlst_entr_id, flat_or_apt_num, house_or_building, street, "
            "district, state_or_province, postal_code, eff_from_dt, eff_to_dt "
            "FROM watchlist WHERE watchlist_id = %s",
            (watchlist_id,),
        )
        row = cur.fetchone()
        if not row:
            return None
        return {
            "watchlist_id": str(row[0]),
            "name": row[1],
            "aliases": row[2] or [],
            "dob": row[3],
            "city": row[4],
            "country": row[5],
            "sanction_type": row[6],
            "risk_level": row[7],
            "ctrp_flag": row[8],
            "yob": row[9],
            "entity_type": row[10],
            "list_source": row[11],
            "wtchlst_entr_id": row[12],
            "flat_or_apt_num": row[13],
            "house_or_building": row[14],
            "street": row[15],
            "district": row[16],
            "state_or_province": row[17],
            "postal_code": row[18],
            "eff_from_dt": row[19],
            "eff_to_dt": row[20],
        }


def find_watchlist_matches(name: str) -> list[dict]:
    """Find active watchlist entries matching a customer name (case-insensitive)."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT watchlist_id, name, aliases, dob, city, country, "
            "sanction_type, risk_level, ctrp_flag, yob, entity_type, list_source, "
            "street, house_or_building, district, postal_code "
            "FROM watchlist "
            "WHERE (LOWER(name) = LOWER(%s) "
            "   OR LOWER(%s) = ANY(SELECT LOWER(unnest(aliases)))) "
            "  AND NOW() BETWEEN COALESCE(eff_from_dt, '2000-01-01') "
            "                AND COALESCE(eff_to_dt, '9999-12-31')",
            (name, name),
        )
        rows = cur.fetchall()
        return [
            {
                "watchlist_id": str(r[0]), "name": r[1], "aliases": r[2] or [],
                "dob": r[3], "city": r[4], "country": r[5],
                "sanction_type": r[6], "risk_level": r[7], "ctrp_flag": r[8],
                "yob": r[9], "entity_type": r[10], "list_source": r[11],
                "street": r[12] or "", "house_or_building": r[13] or "",
                "district": r[14] or "", "postal_code": r[15] or "",
            }
            for r in rows
        ]


# ── CTRP Locations ─────────────────────────────────────────────────

def get_ctrp_cities() -> set[str]:
    """Return set of CTRP-sanctioned city names (lowercase)."""
    with get_cursor() as cur:
        cur.execute("SELECT city FROM ctrp_locations")
        return {row[0].lower() for row in cur.fetchall()}


def is_ctrp_location(city: str) -> bool:
    with get_cursor() as cur:
        cur.execute(
            "SELECT EXISTS(SELECT 1 FROM ctrp_locations WHERE LOWER(city) = LOWER(%s))",
            (city,),
        )
        return cur.fetchone()[0]


# ── City Coordinates ───────────────────────────────────────────────

def get_city_coordinates(city: str, country: str) -> dict | None:
    """Look up city coordinates by city+country."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT city, country, lat, lon, population, region "
            "FROM city_coordinates "
            "WHERE LOWER(city) = LOWER(%s) AND UPPER(country) = UPPER(%s)",
            (city, country),
        )
        row = cur.fetchone()
        if row:
            return {
                "city": row[0], "country": row[1],
                "lat": row[2], "lon": row[3],
                "population": row[4], "region": row[5],
            }
        # Fallback: city name only
        cur.execute(
            "SELECT city, country, lat, lon, population, region "
            "FROM city_coordinates WHERE LOWER(city) = LOWER(%s) LIMIT 1",
            (city,),
        )
        row = cur.fetchone()
        if row:
            return {
                "city": row[0], "country": row[1],
                "lat": row[2], "lon": row[3],
                "population": row[4], "region": row[5],
            }
        return None


def get_all_city_coordinates() -> list[dict]:
    """Load all city coordinates for in-memory caching."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT city, country, lat, lon, population, region "
            "FROM city_coordinates"
        )
        return [
            {
                "city": r[0], "country": r[1], "lat": r[2],
                "lon": r[3], "population": r[4], "region": r[5],
            }
            for r in cur.fetchall()
        ]


# ── Migration Matrix ──────────────────────────────────────────────

def get_diaspora_probability(origin: str, destination: str) -> float:
    with get_cursor() as cur:
        cur.execute(
            "SELECT diaspora_probability FROM migration_matrix "
            "WHERE origin_country = %s AND destination_country = %s",
            (origin, destination),
        )
        row = cur.fetchone()
        return row[0] if row else 0.01


def get_all_migration_data() -> dict[str, float]:
    """Load full migration matrix for in-memory caching."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT origin_country, destination_country, diaspora_probability "
            "FROM migration_matrix"
        )
        return {
            f"{r[0]}|{r[1]}": r[2] for r in cur.fetchall()
        }


# ── Alerts ─────────────────────────────────────────────────────────

def create_alert(customer_id: str, watchlist_id: str = None,
                 reason: str = "ADDRESS_CHANGE",
                 rule_family: str = None, rule_code: str = None,
                 match_fields: dict = None, match_score: float = None) -> str:
    """Create a new alert with optional OWS rule metadata. Returns alert_id."""
    alert_id = str(uuid.uuid4())
    import json
    match_fields_json = json.dumps(match_fields) if match_fields else None
    with get_cursor() as cur:
        cur.execute(
            "INSERT INTO alerts "
            "(alert_id, customer_id, watchlist_id, alert_reason, "
            " rule_family, rule_code, match_fields, match_score, status, created_at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'NEW', NOW())",
            (alert_id, customer_id, watchlist_id, reason,
             rule_family, rule_code, match_fields_json, match_score),
        )
    return alert_id


def get_new_alerts() -> list[dict]:
    """Fetch all alerts with status = 'NEW'."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT alert_id, customer_id, watchlist_id, alert_reason, status, created_at, "
            "rule_family, rule_code, match_score "
            "FROM alerts WHERE status = 'NEW' ORDER BY created_at"
        )
        return [
            {
                "alert_id": str(r[0]),
                "customer_id": str(r[1]) if r[1] else None,
                "watchlist_id": str(r[2]) if r[2] else None,
                "alert_reason": r[3],
                "status": r[4],
                "created_at": r[5],
                "rule_family": r[6],
                "rule_code": r[7],
                "match_score": r[8],
            }
            for r in cur.fetchall()
        ]


def update_alert_status(alert_id: str, status: str):
    with get_cursor() as cur:
        cur.execute(
            "UPDATE alerts SET status = %s WHERE alert_id = %s",
            (status, alert_id),
        )


# ── Historical Cases ──────────────────────────────────────────────

def insert_historical_case(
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
    """Insert a processed case into historical_cases. Returns case_id."""
    case_id = str(uuid.uuid4())
    with get_cursor() as cur:
        cur.execute(
            "INSERT INTO historical_cases "
            "(case_id, alert_id, customer_id, watchlist_id, "
            " customer_city, customer_country, watchlist_city, watchlist_country, "
            " distance_km, distance_norm, country_match, city_match, region_match, "
            " diaspora_probability, ctrp_triggered, historical_fp_similarity, "
            " address_similarity, city_pair_key, risk_score, final_decision, "
            " analyst_label, border_proximity, metro_cluster_match, "
            " street_similarity, postal_match, created_at) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,NOW())",
            (
                case_id, alert_id, customer_id, watchlist_id,
                customer_city, customer_country, watchlist_city, watchlist_country,
                feature_vector[0],  # distance_km
                feature_vector[1],  # distance_norm
                int(feature_vector[2]),  # country_match
                int(feature_vector[3]),  # city_match
                int(feature_vector[4]),  # region_match
                feature_vector[5],  # diaspora_probability
                int(feature_vector[6]),  # ctrp_triggered
                feature_vector[7],  # historical_fp_similarity
                feature_vector[8],  # address_similarity
                city_pair_key,
                risk_score,
                final_decision,
                analyst_label,
                int(feature_vector[9]) if len(feature_vector) > 9 else 0,   # border_proximity
                int(feature_vector[10]) if len(feature_vector) > 10 else 0,  # metro_cluster_match
                feature_vector[11] if len(feature_vector) > 11 else 0.0,     # street_similarity
                feature_vector[12] if len(feature_vector) > 12 else 0.0,     # postal_match
            ),
        )
    return case_id


def get_historical_cases_for_memory(before_timestamp: datetime = None,
                                     limit: int = 5000) -> list[dict]:
    """Retrieve historical cases for the case memory module.
    Enforces temporal isolation via before_timestamp."""
    with get_cursor() as cur:
        if before_timestamp:
            cur.execute(
                "SELECT distance_km, distance_norm, country_match, city_match, "
                "region_match, diaspora_probability, ctrp_triggered, "
                "historical_fp_similarity, address_similarity, "
                "city_pair_key, analyst_label, created_at, "
                "COALESCE(border_proximity, 0), COALESCE(metro_cluster_match, 0), "
                "COALESCE(street_similarity, 0.0), COALESCE(postal_match, 0.0) "
                "FROM historical_cases "
                "WHERE analyst_label IS NOT NULL AND created_at < %s "
                "ORDER BY created_at DESC LIMIT %s",
                (before_timestamp, limit),
            )
        else:
            cur.execute(
                "SELECT distance_km, distance_norm, country_match, city_match, "
                "region_match, diaspora_probability, ctrp_triggered, "
                "historical_fp_similarity, address_similarity, "
                "city_pair_key, analyst_label, created_at, "
                "COALESCE(border_proximity, 0), COALESCE(metro_cluster_match, 0), "
                "COALESCE(street_similarity, 0.0), COALESCE(postal_match, 0.0) "
                "FROM historical_cases "
                "WHERE analyst_label IS NOT NULL "
                "ORDER BY created_at DESC LIMIT %s",
                (limit,),
            )
        rows = cur.fetchall()
        return [
            {
                "distance_km": r[0], "distance_norm": r[1],
                "country_match": r[2], "city_match": r[3],
                "region_match": r[4], "diaspora_probability": r[5],
                "ctrp_triggered": r[6], "historical_fp_similarity": r[7],
                "address_similarity": r[8], "city_pair_key": r[9],
                "analyst_label": r[10], "created_at": r[11],
                "border_proximity": r[12], "metro_cluster_match": r[13],
                "street_similarity": r[14], "postal_match": r[15],
            }
            for r in rows
        ]


def get_historical_cases_by_city_pair(city_pair_key: str,
                                       before_timestamp: datetime = None) -> list[dict]:
    """Exact city-pair lookup for memory module."""
    with get_cursor() as cur:
        if before_timestamp:
            cur.execute(
                "SELECT analyst_label FROM historical_cases "
                "WHERE city_pair_key = %s AND analyst_label IS NOT NULL "
                "AND created_at < %s",
                (city_pair_key, before_timestamp),
            )
        else:
            cur.execute(
                "SELECT analyst_label FROM historical_cases "
                "WHERE city_pair_key = %s AND analyst_label IS NOT NULL",
                (city_pair_key,),
            )
        return [{"analyst_label": r[0]} for r in cur.fetchall()]


# ── Address Change Polling ───────────────────────────────────────

def poll_address_changes(limit: int = 50) -> list[dict]:
    """Fetch customers with unprocessed address changes."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT customer_id, name, dob, nationality, current_address, "
            "previous_address, city, country, address_last_updated, risk_profile, "
            "yob, previous_city, previous_country, address_change_detected_at, "
            "street, house_or_building, district, postal_code "
            "FROM customers "
            "WHERE address_change_processed = FALSE "
            "  AND address_change_detected_at IS NOT NULL "
            "ORDER BY address_change_detected_at ASC "
            "LIMIT %s",
            (limit,),
        )
        rows = cur.fetchall()
        return [
            {
                "customer_id": str(r[0]), "name": r[1], "dob": r[2],
                "nationality": r[3], "current_address": r[4],
                "previous_address": r[5], "city": r[6], "country": r[7],
                "address_last_updated": r[8], "risk_profile": r[9],
                "yob": r[10], "previous_city": r[11], "previous_country": r[12],
                "address_change_detected_at": r[13],
                "street": r[14] or "", "house_or_building": r[15] or "",
                "district": r[16] or "", "postal_code": r[17] or "",
            }
            for r in rows
        ]


def mark_address_change_processed(customer_id: str):
    """Mark a customer's address change as processed."""
    with get_cursor() as cur:
        cur.execute(
            "UPDATE customers SET address_change_processed = TRUE "
            "WHERE customer_id = %s",
            (customer_id,),
        )


# ── Country Risk ─────────────────────────────────────────────────

def get_high_risk_countries() -> list[dict]:
    """Return all high-risk country entries."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT country_code, risk_level, risk_category, list_source "
            "FROM country_risk WHERE risk_level = 'HIGH'"
        )
        return [
            {
                "country_code": r[0], "risk_level": r[1],
                "risk_category": r[2], "list_source": r[3],
            }
            for r in cur.fetchall()
        ]


def is_high_risk_country(country_code: str) -> bool:
    """Check if a country code is classified as high-risk."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT EXISTS(SELECT 1 FROM country_risk "
            "WHERE country_code = %s AND risk_level = 'HIGH')",
            (country_code,),
        )
        return cur.fetchone()[0]


# ── Watchlist Bulk Queries (for OWS Engine) ──────────────────────

def get_watchlist_by_country(country: str) -> list[dict]:
    """Get active watchlist entries for a specific country."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT watchlist_id, name, aliases, dob, city, country, "
            "sanction_type, risk_level, ctrp_flag, yob, entity_type, list_source, "
            "street, house_or_building, district, postal_code "
            "FROM watchlist "
            "WHERE UPPER(country) = UPPER(%s) "
            "  AND NOW() BETWEEN COALESCE(eff_from_dt, '2000-01-01') "
            "                AND COALESCE(eff_to_dt, '9999-12-31')",
            (country,),
        )
        return [
            {
                "watchlist_id": str(r[0]), "name": r[1], "aliases": r[2] or [],
                "dob": r[3], "city": r[4], "country": r[5],
                "sanction_type": r[6], "risk_level": r[7], "ctrp_flag": r[8],
                "yob": r[9], "entity_type": r[10], "list_source": r[11],
                "street": r[12] or "", "house_or_building": r[13] or "",
                "district": r[14] or "", "postal_code": r[15] or "",
            }
            for r in cur.fetchall()
        ]


def get_watchlist_by_name_fuzzy(name: str) -> list[dict]:
    """Get active watchlist entries with names similar to the given name (ILIKE pre-filter)."""
    parts = name.strip().split()
    if not parts:
        return []
    # Use the longest name part for ILIKE matching
    search_term = max(parts, key=len)
    with get_cursor() as cur:
        cur.execute(
            "SELECT watchlist_id, name, aliases, dob, city, country, "
            "sanction_type, risk_level, ctrp_flag, yob, entity_type, list_source, "
            "street, house_or_building, district, postal_code "
            "FROM watchlist "
            "WHERE (name ILIKE %s "
            "   OR EXISTS (SELECT 1 FROM unnest(aliases) a WHERE a ILIKE %s)) "
            "  AND NOW() BETWEEN COALESCE(eff_from_dt, '2000-01-01') "
            "                AND COALESCE(eff_to_dt, '9999-12-31')",
            (f"%{search_term}%", f"%{search_term}%"),
        )
        return [
            {
                "watchlist_id": str(r[0]), "name": r[1], "aliases": r[2] or [],
                "dob": r[3], "city": r[4], "country": r[5],
                "sanction_type": r[6], "risk_level": r[7], "ctrp_flag": r[8],
                "yob": r[9], "entity_type": r[10], "list_source": r[11],
                "street": r[12] or "", "house_or_building": r[13] or "",
                "district": r[14] or "", "postal_code": r[15] or "",
            }
            for r in cur.fetchall()
        ]


def get_all_watchlist_entries() -> list[dict]:
    """Load all active watchlist entries (for OWS engine initialization).
    Excludes expired entries (eff_to_dt in the past)."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT watchlist_id, name, aliases, dob, city, country, "
            "sanction_type, risk_level, ctrp_flag, yob, entity_type, list_source, "
            "street, house_or_building, district, postal_code "
            "FROM watchlist "
            "WHERE NOW() BETWEEN COALESCE(eff_from_dt, '2000-01-01') "
            "                AND COALESCE(eff_to_dt, '9999-12-31')"
        )
        return [
            {
                "watchlist_id": str(r[0]), "name": r[1], "aliases": r[2] or [],
                "dob": r[3], "city": r[4], "country": r[5],
                "sanction_type": r[6], "risk_level": r[7], "ctrp_flag": r[8],
                "yob": r[9], "entity_type": r[10], "list_source": r[11],
                "street": r[12] or "", "house_or_building": r[13] or "",
                "district": r[14] or "", "postal_code": r[15] or "",
            }
            for r in cur.fetchall()
        ]


# ── Analyst Feedback ─────────────────────────────────────────────

def get_pending_review_cases(limit: int = 50) -> list[dict]:
    """Get historical cases with REVIEW decision that lack analyst labels."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT hc.case_id, hc.alert_id, hc.customer_id, hc.watchlist_id, "
            "hc.customer_city, hc.customer_country, hc.watchlist_city, hc.watchlist_country, "
            "hc.risk_score, hc.final_decision, hc.created_at "
            "FROM historical_cases hc "
            "WHERE hc.analyst_label IS NULL AND hc.final_decision = 'UNCERTAIN' "
            "ORDER BY hc.created_at DESC LIMIT %s",
            (limit,),
        )
        return [
            {
                "case_id": str(r[0]), "alert_id": str(r[1]),
                "customer_id": str(r[2]), "watchlist_id": str(r[3]),
                "customer_city": r[4], "customer_country": r[5],
                "watchlist_city": r[6], "watchlist_country": r[7],
                "risk_score": r[8], "final_decision": r[9],
                "created_at": str(r[10]) if r[10] else "",
            }
            for r in cur.fetchall()
        ]


def update_case_label(case_id: str, analyst_label: int, feedback: str = "") -> bool:
    """Set the analyst label on a historical case. Returns True if updated."""
    with get_cursor() as cur:
        cur.execute(
            "UPDATE historical_cases SET analyst_label = %s "
            "WHERE case_id = %s AND analyst_label IS NULL",
            (analyst_label, case_id),
        )
        return cur.rowcount > 0


def record_status_transition(alert_id: str, old_status: str, new_status: str,
                              actor: str = "SYSTEM", reason: str = "") -> None:
    """Record an alert status change in the audit log."""
    with get_cursor() as cur:
        cur.execute(
            "INSERT INTO alert_audit_log (alert_id, old_status, new_status, actor, reason) "
            "VALUES (%s, %s, %s, %s, %s)",
            (alert_id, old_status, new_status, actor, reason),
        )


def get_suppression_rate() -> dict:
    """Get alert suppression/escalation/review rates."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT status, COUNT(*) FROM alerts GROUP BY status"
        )
        counts = {r[0]: r[1] for r in cur.fetchall()}
        total = sum(counts.values()) or 1
        return {
            "total_alerts": sum(counts.values()),
            "suppressed": counts.get("SUPPRESSED", 0),
            "review": counts.get("REVIEW", 0),
            "escalated": counts.get("ESCALATED", 0),
            "new": counts.get("NEW", 0),
            "suppression_rate": counts.get("SUPPRESSED", 0) / total,
            "escalation_rate": counts.get("ESCALATED", 0) / total,
        }


def get_rule_distribution() -> list[dict]:
    """Get alert counts by OWS rule code."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT COALESCE(rule_code, 'UNKNOWN'), COUNT(*) "
            "FROM alerts GROUP BY rule_code ORDER BY COUNT(*) DESC"
        )
        return [{"rule_code": r[0], "count": r[1]} for r in cur.fetchall()]


def get_review_stats() -> dict:
    """Get summary statistics for review cases."""
    with get_cursor() as cur:
        cur.execute(
            "SELECT "
            "  COUNT(*) FILTER (WHERE analyst_label IS NULL AND final_decision = 'UNCERTAIN') AS pending, "
            "  COUNT(*) FILTER (WHERE analyst_label = 0) AS labelled_fp, "
            "  COUNT(*) FILTER (WHERE analyst_label = 1) AS labelled_tp, "
            "  COUNT(*) AS total "
            "FROM historical_cases"
        )
        r = cur.fetchone()
        return {
            "pending_reviews": r[0],
            "labelled_fp": r[1],
            "labelled_tp": r[2],
            "total_cases": r[3],
        }
