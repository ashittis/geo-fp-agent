"""
Decision Engine (N-09)

Three-tier threshold policy with SHAP explainability and audit trail.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class GeoDecision:
    """Complete decision output with audit metadata."""
    alert_id: str
    geo_match_probability: float
    signal: str            # GEO_MISMATCH, UNCERTAIN, GEO_MATCH
    action: str            # auto_suppress, analyst_review, escalate
    confidence: float      # 1 - probability for FP, probability for match
    feature_vector: list[float]
    shap_contributions: dict[str, float]
    explanation: str
    timestamp: str = ""

    def __post_init__(self):
        if not self.timestamp:
            self.timestamp = datetime.now(timezone.utc).isoformat()


import config

SUPPRESS_THRESHOLD = config.SUPPRESS_THRESHOLD
ESCALATE_THRESHOLD = config.ESCALATE_THRESHOLD

FEATURE_NAMES_FOR_SHAP = [
    "distance_km", "distance_norm", "country_match", "city_match",
    "region_match", "diaspora_probability", "ctrp_triggered",
    "historical_fp_similarity", "address_similarity",
    "border_proximity", "metro_cluster_match",
    "street_similarity", "postal_match",
]


def make_decision(
    alert_id: str,
    geo_match_probability: float,
    feature_vector: list[float],
    shap_values: list[float] | None = None,
    customer_city: str = "",
    customer_country: str = "",
    watchlist_city: str = "",
    watchlist_country: str = "",
    rule_code: str = "",
    checked_fields: list[str] | None = None,
) -> GeoDecision:
    """
    Apply three-tier threshold policy and generate decision.

    < 0.30 -> GEO_MISMATCH -> auto_suppress
    0.30 - 0.60 -> UNCERTAIN -> analyst_review
    > 0.60 -> GEO_MATCH -> escalate
    """
    if geo_match_probability < SUPPRESS_THRESHOLD:
        signal = "GEO_MISMATCH"
        action = "auto_suppress"
        confidence = 1.0 - geo_match_probability
    elif geo_match_probability < ESCALATE_THRESHOLD:
        signal = "UNCERTAIN"
        action = "analyst_review"
        confidence = 0.5  # uncertain by definition
    else:
        signal = "GEO_MATCH"
        action = "escalate"
        confidence = geo_match_probability

    # Build SHAP contribution map
    shap_map = {}
    if shap_values and len(shap_values) == len(FEATURE_NAMES_FOR_SHAP):
        for name, val in zip(FEATURE_NAMES_FOR_SHAP, shap_values):
            shap_map[name] = round(val, 4)
    else:
        # Generate approximate contributions from feature values
        shap_map = _approximate_shap(feature_vector)

    explanation = _generate_explanation(
        signal, geo_match_probability, shap_map,
        customer_city, customer_country,
        watchlist_city, watchlist_country,
        feature_vector,
        rule_code=rule_code,
        checked_fields=checked_fields,
    )

    return GeoDecision(
        alert_id=alert_id,
        geo_match_probability=round(geo_match_probability, 4),
        signal=signal,
        action=action,
        confidence=round(confidence, 4),
        feature_vector=feature_vector,
        shap_contributions=shap_map,
        explanation=explanation,
    )


def _approximate_shap(feature_vector: list[float]) -> dict[str, float]:
    """
    Generate approximate SHAP-like contributions when real SHAP is unavailable.
    Uses feature values and known directional relationships.
    """
    if len(feature_vector) < 11:
        return {}

    dist_km = feature_vector[0]
    country_match = feature_vector[2]
    city_match = feature_vector[3]
    region_match = feature_vector[4]
    diaspora = feature_vector[5]
    ctrp = feature_vector[6]
    hist_fp = feature_vector[7]
    addr_sim = feature_vector[8]
    border_prox = feature_vector[9]
    metro_match = feature_vector[10]
    street_sim = feature_vector[11] if len(feature_vector) > 11 else 0.0
    postal = feature_vector[12] if len(feature_vector) > 12 else 0.0

    # Distance: large = toward FP (negative contribution to match prob)
    dist_contrib = -min(dist_km / 2000, 1.0) * 0.8

    return {
        "distance_km": round(dist_contrib, 4),
        "distance_norm": round(dist_contrib * 0.3, 4),
        "country_match": round((country_match - 0.5) * 1.2, 4),
        "city_match": round((city_match - 0.5) * 0.8, 4),
        "region_match": round((region_match - 0.5) * 0.3, 4),
        "diaspora_probability": round((diaspora - 0.5) * 0.4, 4),
        "ctrp_triggered": round(ctrp * 0.5, 4),
        "historical_fp_similarity": round(-(hist_fp - 0.5) * 1.0, 4),
        "address_similarity": round((addr_sim - 0.5) * 0.3, 4),
        "border_proximity": round(border_prox * 0.6, 4),
        "metro_cluster_match": round(metro_match * 0.7, 4),
        "street_similarity": round((street_sim - 0.5) * 0.5, 4),
        "postal_match": round(postal * 0.6, 4),
    }


def _generate_explanation(
    signal: str, probability: float, shap_map: dict,
    cust_city: str, cust_country: str,
    watch_city: str, watch_country: str,
    features: list[float],
    rule_code: str = "",
    checked_fields: list[str] | None = None,
) -> str:
    """Generate human-readable explanation for audit trail."""
    dist_km = features[0] if len(features) > 0 else 0
    hist_fp = features[7] if len(features) > 7 else 0

    # Sort SHAP by absolute magnitude
    sorted_shap = sorted(shap_map.items(), key=lambda x: abs(x[1]), reverse=True)
    top_factors = [f"{name} ({val:+.2f})" for name, val in sorted_shap[:4]]

    parts = []

    # Prepend OWS rule context if available
    if rule_code:
        fields_str = ", ".join(checked_fields) if checked_fields else "unknown fields"
        parts.append(f"Alert triggered by OWS rule {rule_code} (checks {fields_str}).")

    if signal == "GEO_MISMATCH":
        parts.append(f"Geographic mismatch detected.")
        if cust_country != watch_country and cust_country and watch_country:
            parts.append(f"Country mismatch ({cust_country} != {watch_country}).")
        if dist_km > 100:
            parts.append(f"{dist_km:.0f} km separation.")
        if hist_fp > 0.6:
            parts.append(f"{hist_fp:.0%} of similar historical cases were false positives.")
    elif signal == "UNCERTAIN":
        parts.append(f"Insufficient geographic evidence for automated decision.")
        parts.append(f"Probability {probability:.1%} falls in review range.")
    else:
        parts.append(f"Geographic match plausible.")
        if cust_country == watch_country and cust_country:
            parts.append(f"Same country ({cust_country}).")

    parts.append(f"Top factors: {', '.join(top_factors)}.")

    return " ".join(parts)


def format_decision_report(decision: GeoDecision) -> str:
    """Format decision as a readable text report."""
    lines = [
        "=" * 70,
        f"  GEO AGENT DECISION REPORT",
        f"  Alert: {decision.alert_id}",
        "=" * 70,
        f"",
        f"  Signal:      {decision.signal}",
        f"  Action:      {decision.action}",
        f"  Probability: {decision.geo_match_probability:.4f} "
        f"({decision.geo_match_probability:.1%} chance of true match)",
        f"  Confidence:  {decision.confidence:.1%}",
        f"",
        f"  SHAP Feature Contributions:",
    ]

    # Sort SHAP by absolute value
    sorted_shap = sorted(
        decision.shap_contributions.items(),
        key=lambda x: abs(x[1]),
        reverse=True,
    )
    for name, val in sorted_shap:
        direction = "toward match" if val > 0 else "toward FP"
        bar_len = int(abs(val) * 20)
        bar = "#" * bar_len
        lines.append(f"    {name:30s} {val:+.4f}  {bar:20s}  ({direction})")

    lines.extend([
        f"",
        f"  Explanation:",
        f"    {decision.explanation}",
        f"",
        f"  Timestamp: {decision.timestamp}",
        "=" * 70,
    ])

    return "\n".join(lines)
