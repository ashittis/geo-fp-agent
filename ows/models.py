"""
OWS Data Models

Data structures for OWS matching results.
"""

from dataclasses import dataclass, field


@dataclass
class RuleEvalTrace:
    """Per-rule evaluation trace for observability.

    Captures what the rule checked and why it passed or failed,
    against the best name-matching watchlist candidate.
    """
    rule_code: str
    rule_family: str
    watchlist_name: str
    watchlist_city: str
    watchlist_country: str
    field_checks: dict          # e.g. {"name_score": 0.87, "name_passed": True, "city_match": False}
    passed: bool
    num_candidates: int = 0     # how many watchlist candidates were screened


@dataclass
class OWSMatchResult:
    """Result of a single OWS rule evaluation against a customer-watchlist pair.

    The checked_fields list indicates which fields the rule INSPECTS,
    NOT which fields specifically caused the match. This mirrors real OWS
    behavior where the L1 analyst only sees the rule code and knows what
    fields the rule can check, but not which one triggered it.
    """
    customer_id: str
    watchlist_id: str
    rule_family: str            # "ISAN", "ESAN", "COUNTRY_RISK"
    rule_code: str              # "I050", "E010", "IR001", etc.
    checked_fields: list[str] = field(default_factory=list)  # ["Name", "Place", "DOB"]
    match_score: float = 0.0
    customer_name: str = ""
    customer_city: str = ""
    customer_country: str = ""
    watchlist_name: str = ""
    watchlist_city: str = ""
    watchlist_country: str = ""
    watchlist_dob: str | None = None
    customer_dob: str | None = None
    # Street-level address fields (populated when available in DB)
    customer_street: str = ""
    customer_building: str = ""
    customer_district: str = ""
    customer_postal: str = ""
    watchlist_street: str = ""
    watchlist_building: str = ""
    watchlist_district: str = ""
    watchlist_postal: str = ""
