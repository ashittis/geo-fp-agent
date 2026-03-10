"""
GeoAgent Orchestrator (N-01)

Autonomous orchestration layer that manages tool invocation
in a fixed pipeline: N-02 through N-09.

Phase 1: Supports both PostgreSQL-backed and CSV-backed modes.
"""

import os
import sys
import time
from dataclasses import dataclass, field

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from modules.normalization import normalise_address, NormalisedAddress
from modules.geocoder import Geocoder, GeoCoordinate
from modules.distance_calc import compute_distance, DistanceResult
from modules.geo_rules import GeoRuleEngine, RuleSignals
from modules.feature_builder import (
    MigrationLookup, compute_address_similarity, build_feature_vector,
    FEATURE_NAMES,
)
from modules.case_memory import CaseMemory, MemoryResult
from modules.decision_engine import make_decision, format_decision_report, GeoDecision

MODEL_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models")


@dataclass
class OWSAlert:
    """Input alert from Oracle Watchlist Screening or address change detection."""
    alert_id: str
    customer_name: str
    customer_city: str
    customer_country: str
    watchlist_name: str
    watchlist_city: str
    watchlist_country: str
    dob_match: bool = True
    rule_triggered: str = "I050"
    timestamp: str = ""
    # Phase 1 fields
    customer_id: str = ""
    watchlist_id: str = ""
    # Phase 2 fields — OWS rule metadata
    rule_family: str = ""
    rule_code: str = ""
    match_score: float = 0.0


@dataclass
class PipelineContext:
    """Shared context object passed through all pipeline nodes."""
    alert: OWSAlert
    # N-02 outputs
    customer_norm: NormalisedAddress | None = None
    watchlist_norm: NormalisedAddress | None = None
    # N-03 outputs
    customer_coord: GeoCoordinate | None = None
    watchlist_coord: GeoCoordinate | None = None
    # N-04 outputs
    distance: DistanceResult | None = None
    # N-05 outputs
    signals: RuleSignals | None = None
    # N-06 outputs
    diaspora_prob: float = 0.0
    address_similarity: float = 0.0
    feature_vector: list[float] = field(default_factory=list)
    # N-07 outputs
    memory_result: MemoryResult | None = None
    # N-08 outputs
    geo_match_probability: float = 0.0
    # N-09 outputs
    decision: GeoDecision | None = None
    # Timing
    timings: dict = field(default_factory=dict)


class GeoAgent:
    """
    Geo Location Agent — autonomous pipeline orchestrator.

    Receives an OWS alert and sequentially invokes:
      N-02: normalise  →  N-03: geocode  →  N-04: distance
      N-05: rules  →  N-06: features  →  N-07: memory
      N-08: predict  →  N-09: decide

    Supports two modes:
      - use_db=True  → load data from PostgreSQL (Phase 1)
      - use_db=False → load data from CSV files (legacy)
    """

    def __init__(self, model_path: str = "", use_db: bool = False):
        self.use_db = use_db
        self.geocoder = Geocoder()
        self.rule_engine = GeoRuleEngine()
        self.migration = MigrationLookup()
        self.memory = CaseMemory()
        self.model = None

        # Load ML model
        if not model_path:
            model_path = os.path.join(MODEL_DIR, "xgboost_geo_model.pkl")
        self._load_model(model_path)

        # Load data sources
        if use_db:
            self._init_from_db()
        else:
            self._init_from_csv()

    def _init_from_db(self):
        """Initialize all modules from PostgreSQL."""
        self.geocoder.load_from_db()
        self.rule_engine.load_from_db()
        self.migration.load_from_db()
        self.memory.load_from_db()

    def _init_from_csv(self):
        """Initialize all modules from CSV files (legacy mode)."""
        self.geocoder.load_from_csv()
        self.rule_engine.load_from_csv()
        self.migration.load_from_csv()
        self.memory.load_from_csv()

    def _load_model(self, path: str):
        """Load trained XGBoost model."""
        if os.path.exists(path):
            try:
                import joblib
                self.model = joblib.load(path)
            except Exception as e:
                print(f"  Warning: Could not load model from {path}: {e}")
                self.model = None
        else:
            print(f"  Warning: Model not found at {path}. Run training first.")
            self.model = None

    def process_alert(self, alert: OWSAlert, verbose: bool = False) -> GeoDecision:
        """
        Process a single OWS alert through the full pipeline.

        Returns a GeoDecision with probability, signal, action, and explanation.
        """
        ctx = PipelineContext(alert=alert)
        total_start = time.perf_counter()

        # N-02: Address Normalisation
        t0 = time.perf_counter()
        ctx.customer_norm = normalise_address(
            alert.customer_city, alert.customer_country
        )
        ctx.watchlist_norm = normalise_address(
            alert.watchlist_city, alert.watchlist_country
        )
        ctx.timings["N-02_normalise"] = (time.perf_counter() - t0) * 1000

        if verbose:
            print(f"  N-02 Normalise ({ctx.timings['N-02_normalise']:.1f} ms)")
            print(f"    Customer: {alert.customer_city}, {alert.customer_country} "
                  f"-> {{city: {ctx.customer_norm.city}, country: {ctx.customer_norm.country_iso}}}")
            print(f"    Watchlist: {alert.watchlist_city}, {alert.watchlist_country} "
                  f"-> {{city: {ctx.watchlist_norm.city}, country: {ctx.watchlist_norm.country_iso}}}")

        # N-03: Geocoding
        t0 = time.perf_counter()
        ctx.customer_coord = self.geocoder.geocode(
            ctx.customer_norm.city, ctx.customer_norm.country_iso
        )
        ctx.watchlist_coord = self.geocoder.geocode(
            ctx.watchlist_norm.city, ctx.watchlist_norm.country_iso
        )
        ctx.timings["N-03_geocode"] = (time.perf_counter() - t0) * 1000

        if verbose:
            print(f"  N-03 Geocode ({ctx.timings['N-03_geocode']:.1f} ms)")
            if ctx.customer_coord:
                print(f"    Customer: lat={ctx.customer_coord.lat}, lon={ctx.customer_coord.lon}")
            if ctx.watchlist_coord:
                print(f"    Watchlist: lat={ctx.watchlist_coord.lat}, lon={ctx.watchlist_coord.lon}")

        # Handle geocoding failures
        if not ctx.customer_coord or not ctx.watchlist_coord:
            return self._fallback_decision(alert, "Geocoding failed for one or both addresses")

        # N-04: Distance Calculation
        t0 = time.perf_counter()
        ctx.distance = compute_distance(
            ctx.customer_coord.lat, ctx.customer_coord.lon,
            ctx.watchlist_coord.lat, ctx.watchlist_coord.lon,
        )
        ctx.timings["N-04_distance"] = (time.perf_counter() - t0) * 1000

        if verbose:
            print(f"  N-04 Distance ({ctx.timings['N-04_distance']:.1f} ms)")
            print(f"    {ctx.distance.distance_km} km -> {ctx.distance.category.value}")

        # N-05: Geo Rule Engine
        t0 = time.perf_counter()
        ctx.diaspora_prob = self.migration.get_diaspora_probability(
            ctx.watchlist_norm.country_iso, ctx.customer_norm.country_iso
        )
        ctx.signals = self.rule_engine.evaluate(
            customer_city=ctx.customer_norm.city,
            customer_country=ctx.customer_norm.country_iso,
            customer_region=ctx.customer_coord.region,
            watchlist_city=ctx.watchlist_norm.city,
            watchlist_country=ctx.watchlist_norm.country_iso,
            watchlist_region=ctx.watchlist_coord.region,
            distance_km=ctx.distance.distance_km,
            customer_population=ctx.customer_coord.population,
            diaspora_probability=ctx.diaspora_prob,
            address_suppression=ctx.customer_norm.suppression_flag,
        )
        ctx.timings["N-05_rules"] = (time.perf_counter() - t0) * 1000

        if verbose:
            print(f"  N-05 Rules ({ctx.timings['N-05_rules']:.1f} ms)")
            print(f"    country_match={ctx.signals.country_match}, "
                  f"city_match={ctx.signals.city_match}, "
                  f"ctrp_triggered={ctx.signals.ctrp_triggered}, "
                  f"border_proximity={ctx.signals.border_proximity}, "
                  f"metro_cluster={ctx.signals.metro_cluster_match}")

        # N-06: Feature Builder
        t0 = time.perf_counter()
        ctx.address_similarity = compute_address_similarity(
            f"{alert.customer_city}, {alert.customer_country}",
            f"{alert.watchlist_city}, {alert.watchlist_country}",
        )
        # Build partial vector (hist_fp_similarity placeholder = 0.5)
        ctx.feature_vector = build_feature_vector(
            distance=ctx.distance,
            signals=ctx.signals,
            diaspora_prob=ctx.diaspora_prob,
            hist_fp_similarity=0.5,  # placeholder, updated by N-07
            address_similarity=ctx.address_similarity,
        )
        ctx.timings["N-06_features"] = (time.perf_counter() - t0) * 1000

        if verbose:
            print(f"  N-06 Features ({ctx.timings['N-06_features']:.1f} ms)")
            print(f"    diaspora_prob: {ctx.diaspora_prob:.4f}")
            print(f"    addr_similarity: {ctx.address_similarity:.4f}")

        # N-07: Historical Case Memory
        t0 = time.perf_counter()
        city_pair_key = "|".join(sorted([
            ctx.customer_norm.city.lower(),
            ctx.watchlist_norm.city.lower(),
        ]))
        ctx.memory_result = self.memory.query(
            feature_vector=ctx.feature_vector,
            city_pair_key=city_pair_key,
            k=20,
            alert_timestamp=alert.timestamp,
        )
        # Update feature vector with actual hist_fp_similarity
        ctx.feature_vector[7] = ctx.memory_result.hist_fp_similarity
        ctx.timings["N-07_memory"] = (time.perf_counter() - t0) * 1000

        if verbose:
            print(f"  N-07 Memory ({ctx.timings['N-07_memory']:.1f} ms)")
            print(f"    hist_fp_similarity: {ctx.memory_result.hist_fp_similarity:.4f} "
                  f"({ctx.memory_result.strategy}, "
                  f"neighbours={ctx.memory_result.num_neighbours}, "
                  f"pair_matches={ctx.memory_result.num_pair_matches})")
            print(f"    Final vector: {[round(v, 4) for v in ctx.feature_vector]}")

        # N-08: XGBoost Prediction
        t0 = time.perf_counter()
        if self.model is not None:
            import numpy as np
            features_array = np.array([ctx.feature_vector])
            ctx.geo_match_probability = float(
                self.model.predict_proba(features_array)[0, 1]
            )
        else:
            # Heuristic fallback when model is not available
            ctx.geo_match_probability = self._heuristic_score(ctx)
        ctx.timings["N-08_xgboost"] = (time.perf_counter() - t0) * 1000

        if verbose:
            print(f"  N-08 XGBoost ({ctx.timings['N-08_xgboost']:.1f} ms)")
            print(f"    geo_match_probability: {ctx.geo_match_probability:.4f}")

        # N-09: Decision Engine
        t0 = time.perf_counter()
        shap_values = self._compute_shap(ctx) if self.model else None
        ctx.decision = make_decision(
            alert_id=alert.alert_id,
            geo_match_probability=ctx.geo_match_probability,
            feature_vector=ctx.feature_vector,
            shap_values=shap_values,
            customer_city=ctx.customer_norm.city,
            customer_country=ctx.customer_norm.country_iso,
            watchlist_city=ctx.watchlist_norm.city,
            watchlist_country=ctx.watchlist_norm.country_iso,
        )
        ctx.timings["N-09_decision"] = (time.perf_counter() - t0) * 1000
        ctx.timings["total"] = (time.perf_counter() - total_start) * 1000

        if verbose:
            print(f"  N-09 Decision ({ctx.timings['N-09_decision']:.1f} ms)")
            print(f"    Signal: {ctx.decision.signal}")
            print(f"    Action: {ctx.decision.action}")
            print(f"\n  Total pipeline latency: {ctx.timings['total']:.1f} ms")

        return ctx.decision

    def _compute_shap(self, ctx: PipelineContext) -> list[float] | None:
        """Compute SHAP values if model supports it."""
        try:
            importances = self.model.feature_importances_
            shap_approx = []
            for i, (imp, val) in enumerate(zip(importances, ctx.feature_vector)):
                if FEATURE_NAMES[i] in ("country_match", "city_match", "region_match",
                                         "ctrp_triggered", "border_proximity", "metro_cluster_match"):
                    shap_approx.append(imp * (val - 0.5) * 2)
                elif FEATURE_NAMES[i] in ("distance_km", "distance_norm"):
                    shap_approx.append(-imp * min(val / 5000, 1.0))
                elif FEATURE_NAMES[i] == "historical_fp_similarity":
                    shap_approx.append(-imp * (val - 0.5))
                else:
                    shap_approx.append(imp * (val - 0.5))
            return shap_approx
        except Exception:
            return None

    def _heuristic_score(self, ctx: PipelineContext) -> float:
        """Fallback scoring when ML model is not available."""
        score = 0.5
        if ctx.signals.country_match:
            score += 0.2
        else:
            score -= 0.2
        if ctx.signals.city_match:
            score += 0.15
        if ctx.signals.border_proximity:
            score += 0.15
        if ctx.signals.metro_cluster_match:
            score += 0.15
        if ctx.distance and ctx.distance.distance_km > 1000:
            score -= 0.2
        if ctx.signals.ctrp_triggered:
            score += 0.1
        if ctx.memory_result and ctx.memory_result.hist_fp_similarity > 0.7:
            score -= 0.15
        return max(0.0, min(1.0, score))

    def _fallback_decision(self, alert: OWSAlert, reason: str) -> GeoDecision:
        """Generate UNCERTAIN decision when pipeline cannot complete."""
        return make_decision(
            alert_id=alert.alert_id,
            geo_match_probability=0.5,
            feature_vector=[0] * 11,
            customer_city=alert.customer_city,
            customer_country=alert.customer_country,
            watchlist_city=alert.watchlist_city,
            watchlist_country=alert.watchlist_country,
        )
