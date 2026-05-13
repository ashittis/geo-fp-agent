"""
Address Change Monitor

Polls the customers table for unprocessed address changes,
runs OWS screening, then dispatches alerts through the GEO Agent pipeline.
"""

import os
import sys
import signal
import threading
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from agents.geo_agent import GeoAgent, OWSAlert, PipelineContext
from modules.decision_engine import GeoDecision
from modules.feature_builder import FEATURE_NAMES
from ows.engine import OWSEngine
from utils.string_similarity import normalize_text as _norm_text
from ows.models import OWSMatchResult, RuleEvalTrace
from db import queries
from services.alert_service import complete_alert, store_case_result


class AddressChangeMonitor:
    """
    Event-driven monitor that detects address changes and processes them
    through OWS screening and the GEO Agent pipeline.
    """

    def __init__(self, ows_engine: OWSEngine, geo_agent: GeoAgent,
                 poll_interval: float = 5.0, ws_manager=None):
        self._ows_engine = ows_engine
        self._geo_agent = geo_agent
        self._poll_interval = poll_interval
        self._running = False
        self._ws = ws_manager  # optional WebSocket manager for live events

    def _emit(self, event: dict):
        """Broadcast a WebSocket event if a manager is attached."""
        if self._ws:
            self._ws.broadcast_sync(event)

    def _emit_text(self, text: str):
        """Print to stdout AND broadcast as terminal_output WS event."""
        print(text)
        if self._ws:
            self._ws.broadcast_sync({"type": "terminal_output", "text": text})

    def start(self):
        """Start the monitoring loop. Blocks until stop() is called."""
        self._running = True

        # Graceful shutdown on Ctrl+C
        def _handle_signal(sig, frame):
            print("\n\n  Shutdown signal received. Stopping monitor...")
            self._running = False

        if threading.current_thread() is threading.main_thread():
            signal.signal(signal.SIGINT, _handle_signal)

        print(_separator())
        print("  Waiting for address changes... (poll: {:.0f}s)".format(self._poll_interval))
        print(_separator())

        while self._running:
            changes = queries.poll_address_changes(limit=50)
            if changes:
                for customer in changes:
                    self._process_change(customer)
            else:
                time.sleep(self._poll_interval)

        print("\n  Monitor stopped.")

    def stop(self):
        """Signal the monitor to stop after current iteration."""
        self._running = False

    def process_single(self, customer: dict):
        """Process a single customer change (used for immediate processing after simulation)."""
        self._process_change(customer)

    def _process_change(self, customer: dict):
        """Process a single address change through OWS + GEO pipeline."""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cust_id = customer["customer_id"]

        prev_city    = customer.get("previous_city") or "Unknown"
        prev_country = customer.get("previous_country") or "??"

        # Guard: skip if address didn't actually change
        if (prev_city.lower() == customer["city"].lower() and
                prev_country.upper() == customer["country"].upper()):
            queries.mark_address_change_processed(cust_id)
            self._emit_text(f"\n  [Skip] {customer['name']} — old address equals new address ({prev_city}, {prev_country}). Marked processed.")
            return

        # ── [Trigger] Address Change ──────────────────────────────────────
        self._emit_text(f"\n{'═' * 55}")
        self._emit_text(f"  [Trigger] Address Change Detected")
        self._emit_text(f"{'═' * 55}")
        self._emit_text(f"\n  Customer ID : {cust_id}")
        self._emit_text(f"  Name        : {customer['name']}")
        self._emit_text(f"  Old Address : {prev_city}, {prev_country}")
        self._emit_text(f"  New Address : {customer['city']}, {customer['country']}")
        if customer.get("nationality"):
            self._emit_text(f"  Nationality : {customer['nationality']}")
        if customer.get("dob"):
            self._emit_text(f"  DOB         : {customer['dob']}")

        self._emit({
            "type": "address_change_detected",
            "customer_id": cust_id,
            "customer_name": customer["name"],
            "old_city": prev_city,
            "old_country": prev_country,
            "new_city": customer["city"],
            "new_country": customer["country"],
            "nationality": customer.get("nationality"),
            "timestamp": now,
        })

        # ── OWS Screening ────────────────────────────────────────────────
        self._emit_text(f"\n{'─' * 55}")
        self._emit_text(f"  [{now}] OWS Rule Evaluation")
        self._emit_text(f"{'─' * 55}")

        matches, traces = self._ows_engine.screen_customer_with_trace(customer)
        _print_ows_trace(traces, matches, emit_fn=self._emit_text)

        triggered_rules = sorted(set(m.rule_code for m in matches))
        total_candidates = max((t.num_candidates for t in traces if t.num_candidates > 0), default=0)
        self._emit({
            "type": "ows_screening_complete",
            "customer_id": cust_id,
            "rules_evaluated": len(traces),
            "matches_found": len(matches),
            "rules_triggered": triggered_rules,
            "candidates_screened": total_candidates,
            "timestamp": now,
        })

        if not matches:
            queries.mark_address_change_processed(cust_id)
            self._emit_text(f"\n  ✓ No watchlist matches — customer cleared.")
            self._emit_text(_separator())
            self._emit_text("  Waiting for next address change... (poll: {:.0f}s)".format(self._poll_interval))
            self._emit_text(_separator())
            return

        # Generate alerts in DB
        alert_ids = self._ows_engine.generate_alerts(matches)

        # ── GEO Pipeline ─────────────────────────────────────────────────
        total_start = time.perf_counter()
        results = {"SUPPRESSED": 0, "REVIEW": 0, "ESCALATED": 0}

        for idx, (match, alert_id) in enumerate(zip(matches, alert_ids), 1):
            self._emit_text(f"\n{'═' * 55}")
            self._emit_text(f"  [{now}] GEO Pipeline — Alert {idx}/{len(matches)}")
            self._emit_text(f"{'═' * 55}")
            self._emit_text(f"\n  Customer  : {match.customer_name} ({match.customer_city}, {match.customer_country})")
            self._emit_text(f"  Watchlist : {match.watchlist_name} ({match.watchlist_city}, {match.watchlist_country})")
            self._emit_text(f"  OWS Rule  : {match.rule_code}  ({_rule_description(match.rule_code)})")
            self._emit_text(f"  Fields    : {', '.join(match.checked_fields)}")
            self._emit_text(f"  Score     : {match.match_score:.3f}")

            # Normalise city/country so the Geo pipeline geocoder can resolve
            # obfuscated inputs (e.g. "L i s b o n" → "Lisbon", "P T" → "PT").
            raw_city = match.customer_city or customer["city"] or ""
            raw_country = match.customer_country or customer["country"] or ""
            norm_city = _norm_text(raw_city).title() if raw_city else raw_city
            norm_country = _norm_text(raw_country).upper() if raw_country else raw_country

            ows_alert = OWSAlert(
                alert_id=alert_id,
                customer_name=match.customer_name,
                customer_city=norm_city,
                customer_country=norm_country,
                watchlist_name=match.watchlist_name,
                watchlist_city=match.watchlist_city,
                watchlist_country=match.watchlist_country,
                dob_match="DOB" in match.checked_fields,
                rule_triggered=match.rule_code,
                customer_id=match.customer_id,
                watchlist_id=match.watchlist_id,
                rule_family=match.rule_family,
                rule_code=match.rule_code,
                match_score=match.match_score,
                checked_fields=match.checked_fields,
                customer_street=match.customer_street,
                customer_building=match.customer_building,
                customer_district=match.customer_district,
                customer_postal=match.customer_postal,
                watchlist_street=match.watchlist_street,
                watchlist_building=match.watchlist_building,
                watchlist_district=match.watchlist_district,
                watchlist_postal=match.watchlist_postal,
            )

            decision, ctx = self._geo_agent.process_alert(ows_alert, return_context=True)

            _print_pipeline_trace(ctx, decision, emit_fn=self._emit_text)

            status_map = {"GEO_MISMATCH": "SUPPRESSED", "UNCERTAIN": "REVIEW", "GEO_MATCH": "ESCALATED"}
            self._emit({
                "type": "geo_pipeline_complete",
                "alert_id": alert_id,
                "alert_index": idx,
                "alert_total": len(matches),
                "customer_name": match.customer_name,
                "customer_city": (ctx.customer_norm.city if ctx.customer_norm else None) or match.customer_city or customer["city"],
                "customer_country": (ctx.customer_norm.country_iso if ctx.customer_norm else None) or match.customer_country or customer["country"],
                "watchlist_name": match.watchlist_name,
                "watchlist_city": match.watchlist_city,
                "watchlist_country": match.watchlist_country,
                "rule_code": match.rule_code,
                "rule_family": match.rule_family,
                "match_score": round(float(match.match_score), 4),
                "distance_km": round(float(ctx.distance.distance_km), 1) if ctx.distance else None,
                "geo_match_probability": round(float(decision.geo_match_probability), 4),
                "signal": decision.signal,
                "action": decision.action,
                "status": status_map.get(decision.signal, "REVIEW"),
                "explanation": decision.explanation,
                "timestamp": now,
            })

            # Update alert status and store case
            complete_alert(alert_id, decision.signal)

            city_pair_key = "::".join(sorted([
                f"{(match.customer_city or '').lower()}|{(match.customer_country or '').upper()}",
                f"{(match.watchlist_city or '').lower()}|{(match.watchlist_country or '').upper()}",
            ]))

            store_case_result(
                alert_id=alert_id,
                customer_id=match.customer_id,
                watchlist_id=match.watchlist_id,
                customer_city=match.customer_city or customer["city"],
                customer_country=match.customer_country or customer["country"],
                watchlist_city=match.watchlist_city,
                watchlist_country=match.watchlist_country,
                feature_vector=decision.feature_vector,
                city_pair_key=city_pair_key,
                risk_score=decision.geo_match_probability,
                final_decision=decision.signal,
            )

            results[status_map.get(decision.signal, "REVIEW")] += 1

        elapsed = time.perf_counter() - total_start

        # ── Summary ───────────────────────────────────────────────────────
        self._emit_text(f"\n{'═' * 55}")
        self._emit_text(f"  [{now}] Summary")
        self._emit_text(f"{'═' * 55}\n")
        self._emit_text(f"  Total alerts     : {len(matches)}")
        self._emit_text(f"  Suppressed       : {results['SUPPRESSED']}")
        self._emit_text(f"  Review           : {results['REVIEW']}")
        self._emit_text(f"  Escalated        : {results['ESCALATED']}")
        self._emit_text(f"  Processing time  : {elapsed:.2f}s")

        self._emit({
            "type": "customer_processing_summary",
            "customer_id": cust_id,
            "customer_name": customer["name"],
            "total_alerts": len(matches),
            "suppressed": results["SUPPRESSED"],
            "review": results["REVIEW"],
            "escalated": results["ESCALATED"],
            "processing_ms": round(elapsed * 1000, 1),
            "timestamp": now,
        })

        try:
            from db.queries import get_suppression_rate
            sr = get_suppression_rate()
            self._emit({
                "type": "stats_update",
                "suppressed": sr["suppressed"],
                "review": sr["review"],
                "escalated": sr["escalated"],
                "total": sr["total_alerts"],
                "suppression_rate": sr["suppression_rate"],
                "timestamp": now,
            })
        except Exception:
            pass

        # Mark as processed
        queries.mark_address_change_processed(cust_id)

        self._emit_text(_separator())
        self._emit_text("  Waiting for next address change... (poll: {:.0f}s)".format(self._poll_interval))
        self._emit_text(_separator())


# ── Trace Formatters ─────────────────────────────────────────────────────────

def _print_ows_trace(traces: list[RuleEvalTrace], matches: list[OWSMatchResult], emit_fn=print) -> None:
    """Print full per-rule OWS evaluation trace."""
    triggered = sorted(set(m.rule_code for m in matches))
    total_candidates = max((t.num_candidates for t in traces if t.num_candidates > 0), default=0)

    if total_candidates:
        emit_fn(f"\n  Candidates screened : {total_candidates} watchlist entries (pre-filtered by name)")
    else:
        emit_fn(f"\n  No name candidates found in watchlist.")

    # Group by family for cleaner output
    isan_traces  = [t for t in traces if t.rule_family == "ISAN"]
    esan_traces  = [t for t in traces if t.rule_family == "ESAN"]
    cr_traces    = [t for t in traces if t.rule_family == "COUNTRY_RISK"]

    for section_label, section_traces in [
        ("Individual Sanctions (ISAN)", isan_traces),
        ("Entity Sanctions (ESAN)",     esan_traces),
        ("Country Risk",                cr_traces),
    ]:
        if not section_traces:
            continue
        emit_fn(f"\n  ── {section_label} ──")
        for trace in section_traces:
            _print_rule_trace(trace, emit_fn=emit_fn)

    emit_fn(f"\n  {'─' * 45}")
    emit_fn(f"  Rules evaluated : {len(traces)}")
    emit_fn(f"  Matches found   : {len(matches)}")
    emit_fn(f"  Rules triggered : {', '.join(triggered) if triggered else 'None'}")


def _print_rule_trace(trace: RuleEvalTrace, emit_fn=print) -> None:
    """Print a single rule's evaluation result."""
    status = "✓ MATCH" if trace.passed else "✗ NO MATCH"
    emit_fn(f"\n  Rule {trace.rule_code:6s}  ({_rule_description(trace.rule_code)})")

    fc = trace.field_checks

    # ISAN / ESAN rules — show field-by-field
    if trace.rule_family in ("ISAN", "ESAN"):
        name_score  = fc.get("name_score", 0.0)
        name_passed = fc.get("name_passed", False)
        emit_fn(f"    → Name Score    : {name_score:.3f}  {'✓ PASS (≥0.75)' if name_passed else '✗ FAIL (<0.75)'}")
        if trace.watchlist_name:
            emit_fn(f"    → Best Candidate: {trace.watchlist_name} ({trace.watchlist_city}, {trace.watchlist_country})")
        emit_fn(f"    → City Match    : {'YES' if fc.get('city_match') else 'NO'}")
        emit_fn(f"    → Country Match : {'YES' if fc.get('country_match') else 'NO'}")
        if "dob_exact" in fc:
            emit_fn(f"    → DOB Exact     : {'YES' if fc['dob_exact'] else 'NO'}")
        if "yob_match" in fc:
            emit_fn(f"    → YOB Match     : {'YES' if fc['yob_match'] else 'NO'}")
        if "dob_similar" in fc:
            emit_fn(f"    → DOB Similar   : {'YES' if fc['dob_similar'] else 'NO'}")
        if "dob_conflict" in fc:
            emit_fn(f"    → DOB Conflict  : {'YES' if fc['dob_conflict'] else 'NO'}")

    # Country risk rules — show risk check
    elif trace.rule_code == "IR001":
        country   = fc.get("residency_country", "N/A")
        is_risk   = fc.get("is_high_risk", False)
        emit_fn(f"    → Residency Country : {country}  {'[HIGH RISK]' if is_risk else '[CLEAR]'}")
    elif trace.rule_code == "IN001":
        nat     = fc.get("nationality", "N/A")
        is_risk = fc.get("is_high_risk", False)
        emit_fn(f"    → Nationality       : {nat}  {'[HIGH RISK]' if is_risk else '[CLEAR]'}")
    elif trace.rule_code == "IR101":
        city     = fc.get("customer_city", "N/A")
        is_ctrp  = fc.get("is_ctrp_city", False)
        emit_fn(f"    → Customer City     : {city}  {'[CTRP LOCATION]' if is_ctrp else '[NOT CTRP]'}")

    emit_fn(f"    → RESULT        : {status}")


def _print_pipeline_trace(ctx: PipelineContext, decision: GeoDecision, emit_fn=print) -> None:
    """Print full N-02 through N-09 pipeline trace."""

    # N-02
    emit_fn(f"\n  {'─' * 45}")
    emit_fn(f"  [N-02] Address Normalisation  ({ctx.timings.get('N-02_normalise', 0):.1f} ms)")
    if ctx.customer_norm:
        emit_fn(f"    Customer  →  city: {ctx.customer_norm.city},  country: {ctx.customer_norm.country_iso}")
    if ctx.watchlist_norm:
        emit_fn(f"    Watchlist →  city: {ctx.watchlist_norm.city},  country: {ctx.watchlist_norm.country_iso}")

    # N-03
    emit_fn(f"\n  [N-03] Geocoding  ({ctx.timings.get('N-03_geocode', 0):.1f} ms)")
    if ctx.customer_coord:
        emit_fn(f"    Customer  →  lat={ctx.customer_coord.lat:.4f},  lon={ctx.customer_coord.lon:.4f}")
    else:
        emit_fn(f"    Customer  →  coordinates not found")
    if ctx.watchlist_coord:
        emit_fn(f"    Watchlist →  lat={ctx.watchlist_coord.lat:.4f},  lon={ctx.watchlist_coord.lon:.4f}")
    else:
        emit_fn(f"    Watchlist →  coordinates not found")

    # N-04
    emit_fn(f"\n  [N-04] Distance Calculation  ({ctx.timings.get('N-04_distance', 0):.1f} ms)")
    if ctx.distance:
        emit_fn(f"    Distance  : {ctx.distance.distance_km:.1f} km")
        emit_fn(f"    Category  : {ctx.distance.category.value}")
    else:
        emit_fn(f"    Distance  : N/A (geocoding failed)")

    # N-05
    emit_fn(f"\n  [N-05] Geo Rules  ({ctx.timings.get('N-05_rules', 0):.1f} ms)")
    if ctx.signals:
        s = ctx.signals
        emit_fn(f"    country_match        = {s.country_match}")
        emit_fn(f"    city_match           = {s.city_match}")
        emit_fn(f"    region_match         = {s.region_match}")
        emit_fn(f"    ctrp_triggered       = {s.ctrp_triggered}")
        emit_fn(f"    border_proximity     = {s.border_proximity}")
        emit_fn(f"    metro_cluster_match  = {s.metro_cluster_match}")
        emit_fn(f"    migration_plausible  = {s.migration_plausible}")
        emit_fn(f"    diaspora_probability = {ctx.diaspora_prob:.4f}")

    # N-06
    emit_fn(f"\n  [N-06] Feature Vector  ({ctx.timings.get('N-06_features', 0):.1f} ms)")
    if ctx.feature_vector:
        fv = ctx.feature_vector
        labels = FEATURE_NAMES
        for name, val in zip(labels, fv):
            note = "  ← updated by N-07" if name == "historical_fp_similarity" else ""
            emit_fn(f"    {name:<28} = {val:.4f}{note}")
        vec_str = "[" + ", ".join(f"{v:.3f}" for v in fv) + "]"
        emit_fn(f"\n    Vector: {vec_str}")

    # N-07
    emit_fn(f"\n  [N-07] Historical Memory  ({ctx.timings.get('N-07_memory', 0):.1f} ms)")
    if ctx.memory_result:
        mr = ctx.memory_result
        emit_fn(f"    Strategy           : {mr.strategy}")
        emit_fn(f"    Neighbours found   : {mr.num_neighbours}")
        emit_fn(f"    City pair matches  : {mr.num_pair_matches}")
        emit_fn(f"    hist_fp_similarity : {mr.hist_fp_similarity:.4f}")

    # N-08
    emit_fn(f"\n  [N-08] XGBoost Prediction  ({ctx.timings.get('N-08_xgboost', 0):.1f} ms)")
    if ctx.feature_vector:
        vec_str = "[" + ", ".join(f"{v:.3f}" for v in ctx.feature_vector) + "]"
        emit_fn(f"    Input  : {vec_str}")
    emit_fn(f"    Output : {ctx.geo_match_probability:.4f}  (geo_match_probability)")

    # N-09
    emit_fn(f"\n  [N-09] Decision Engine  ({ctx.timings.get('N-09_decision', 0):.1f} ms)")
    prob = ctx.geo_match_probability
    if prob < 0.30:
        threshold_label = "< 0.30 → SUPPRESS"
    elif prob <= 0.60:
        threshold_label = "0.30–0.60 → REVIEW"
    else:
        threshold_label = "> 0.60 → ESCALATE"
    signal_labels = {
        "GEO_MISMATCH": "FALSE POSITIVE → SUPPRESS",
        "UNCERTAIN":    "UNCERTAIN → REVIEW",
        "GEO_MATCH":    "TRUE MATCH → ESCALATE",
    }
    emit_fn(f"    Threshold  : {threshold_label}")
    emit_fn(f"    Probability: {prob:.4f}")
    emit_fn(f"    Signal     : {decision.signal}")
    emit_fn(f"    Decision   : {signal_labels.get(decision.signal, decision.signal)}")

    # Model Explanation (SHAP)
    if decision.shap_contributions:
        emit_fn(f"\n  [Model Explanation]")
        sorted_shap = sorted(
            decision.shap_contributions.items(),
            key=lambda x: abs(x[1]), reverse=True,
        )
        emit_fn(f"    Top contributing factors:")
        for feat, val in sorted_shap[:5]:
            direction = "→ pushes toward TRUE MATCH" if val > 0 else "→ pushes toward FALSE POSITIVE"
            emit_fn(f"      {feat:<28}  {val:+.4f}  {direction}")

    if decision.explanation:
        emit_fn(f"\n    Conclusion:")
        for sentence in [s.strip().rstrip(".") for s in decision.explanation.split(". ") if s.strip()]:
            emit_fn(f"      - {sentence}")

    emit_fn(f"\n  Total pipeline latency: {ctx.timings.get('total', 0):.1f} ms")


# ── Helpers ──────────────────────────────────────────────────────────────────

def _separator() -> str:
    return "\n" + "─" * 55


def _rule_description(rule_code: str) -> str:
    """Short human-readable description of a rule code."""
    descriptions = {
        "I050": "Name + Place + DOB",
        "I040": "Name + Place + YOB",
        "I030": "Name + Place + DOB within tolerance",
        "I020": "Name + Place + YOB conflict",
        "I010": "Name + Place",
        "E030": "Entity Name + City + Country",
        "E020": "Entity Name + City",
        "E010": "Entity Name + Country",
        "IR001": "Residency country risk",
        "IN001": "Nationality country risk",
        "IR101": "CTRP city risk",
    }
    return descriptions.get(rule_code, rule_code)
