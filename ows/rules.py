"""
OWS Rule Definitions

Simulates Oracle Watchlist Screening rules using realistic numbered codes.

Each rule defines a SET of fields it checks (Name, Place, DOB, etc.) and fires
if sufficient fields match. The output is OPAQUE — it says "rule I050 fired"
but does NOT report which specific field caused the match.

This mirrors real OWS behavior where the L1 analyst only knows the rule code
and what fields the rule inspects, but not which one triggered it.
"""

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

from .models import OWSMatchResult


# ── Name Similarity ──────────────────────────────────────────────

def _tokenize(text: str) -> set[str]:
    return set(re.findall(r'\w+', text.lower()))


def _name_similarity(name1: str, name2: str) -> float:
    """Compute name similarity using token overlap cosine + normalised edit distance."""
    tokens1 = _tokenize(name1)
    tokens2 = _tokenize(name2)
    if not tokens1 or not tokens2:
        return 0.0

    all_tokens = tokens1 | tokens2
    vec1 = Counter({t: 1 for t in tokens1})
    vec2 = Counter({t: 1 for t in tokens2})

    dot = sum(vec1[t] * vec2[t] for t in all_tokens)
    mag1 = sum(v ** 2 for v in vec1.values()) ** 0.5
    mag2 = sum(v ** 2 for v in vec2.values()) ** 0.5
    cosine = dot / (mag1 * mag2) if (mag1 * mag2) > 0 else 0.0

    s1, s2 = name1.lower(), name2.lower()
    lev = _levenshtein(s1, s2)
    max_len = max(len(s1), len(s2), 1)
    norm_lev = lev / max_len

    return 0.7 * cosine + 0.3 * (1.0 - norm_lev)


def _levenshtein(s1: str, s2: str) -> int:
    if len(s1) < len(s2):
        return _levenshtein(s2, s1)
    if len(s2) == 0:
        return len(s1)
    prev_row = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        curr_row = [i + 1]
        for j, c2 in enumerate(s2):
            curr_row.append(min(prev_row[j + 1] + 1, curr_row[j] + 1,
                                prev_row[j] + (c1 != c2)))
        prev_row = curr_row
    return prev_row[-1]


def _check_name_match(customer: dict, watchlist: dict,
                      threshold: float = 0.75) -> tuple[bool, float]:
    """Check if customer name matches watchlist name or aliases."""
    cust_name = customer.get("name", "")
    wl_name = watchlist.get("name", "")
    best_score = _name_similarity(cust_name, wl_name)

    for alias in watchlist.get("aliases", []):
        score = _name_similarity(cust_name, alias)
        if score > best_score:
            best_score = score

    return best_score >= threshold, best_score


def _city_match(customer: dict, watchlist: dict) -> bool:
    c = (customer.get("city") or "").lower().strip()
    w = (watchlist.get("city") or "").lower().strip()
    return c != "" and c == w


def _country_match(customer: dict, watchlist: dict) -> bool:
    c = (customer.get("country") or "").upper().strip()
    w = (watchlist.get("country") or "").upper().strip()
    return c != "" and c == w


def _get_dob(record: dict) -> date | None:
    dob = record.get("dob")
    if isinstance(dob, date):
        return dob
    return None


def _get_yob(record: dict) -> int | None:
    yob = record.get("yob")
    if yob is not None:
        return int(yob)
    dob = _get_dob(record)
    if dob:
        return dob.year
    return None


def _dob_exact_match(customer: dict, watchlist: dict) -> bool:
    d1 = _get_dob(customer)
    d2 = _get_dob(watchlist)
    return d1 is not None and d2 is not None and d1 == d2


def _yob_match(customer: dict, watchlist: dict) -> bool:
    y1 = _get_yob(customer)
    y2 = _get_yob(watchlist)
    return y1 is not None and y2 is not None and y1 == y2


def _dob_similar(customer: dict, watchlist: dict, tolerance_years: int = 2) -> bool:
    d1 = _get_dob(customer)
    d2 = _get_dob(watchlist)
    if d1 is None or d2 is None:
        return False
    diff = abs((d1 - d2).days) / 365.25
    return diff <= tolerance_years


def _dob_conflict(customer: dict, watchlist: dict) -> bool:
    """DOB conflict: YOB matches but full DOB differs."""
    if not _yob_match(customer, watchlist):
        return False
    d1 = _get_dob(customer)
    d2 = _get_dob(watchlist)
    if d1 is None or d2 is None:
        return False
    return d1 != d2


# ── Rule Definition ──────────────────────────────────────────────

@dataclass
class RuleDefinition:
    """Data-driven rule definition. Each rule is a numbered code
    that checks a set of fields. The output is opaque."""
    code: str                       # "I050", "I040", etc.
    family: str                     # "ISAN", "ESAN"
    checked_fields: list[str] = field(default_factory=list)  # ["Name", "Place", "DOB"]
    entity_type: str = "INDIVIDUAL" # "INDIVIDUAL" or "ENTITY"
    requires_name: bool = True
    requires_place: bool = True     # city OR country must match
    requires_city_and_country: bool = False  # both city AND country (for E030)
    requires_city_only: bool = False         # city but not necessarily country (for E020)
    requires_country_only: bool = False      # country but not necessarily city (for E010)
    requires_dob_exact: bool = False
    requires_yob: bool = False
    requires_dob_similar: bool = False
    requires_dob_conflict: bool = False


# ── Rule Definitions Table ───────────────────────────────────────

RULE_DEFINITIONS = [
    # ISAN — Individual Sanctions
    RuleDefinition(
        code="I050", family="ISAN",
        checked_fields=["Name", "Place", "DOB"],
        entity_type="INDIVIDUAL",
        requires_name=True, requires_place=True, requires_dob_exact=True,
    ),
    RuleDefinition(
        code="I040", family="ISAN",
        checked_fields=["Name", "Place", "YOB"],
        entity_type="INDIVIDUAL",
        requires_name=True, requires_place=True, requires_yob=True,
    ),
    RuleDefinition(
        code="I030", family="ISAN",
        checked_fields=["Name", "Place", "DOB", "DOB Diff"],
        entity_type="INDIVIDUAL",
        requires_name=True, requires_place=True, requires_dob_similar=True,
    ),
    RuleDefinition(
        code="I020", family="ISAN",
        checked_fields=["Name", "Place", "YOB", "DOB Diff"],
        entity_type="INDIVIDUAL",
        requires_name=True, requires_place=True, requires_dob_conflict=True,
    ),
    RuleDefinition(
        code="I010", family="ISAN",
        checked_fields=["Name", "Place"],
        entity_type="INDIVIDUAL",
        requires_name=True, requires_place=True,
    ),

    # ESAN — Entity Sanctions
    RuleDefinition(
        code="E030", family="ESAN",
        checked_fields=["Name", "Place"],
        entity_type="ENTITY",
        requires_name=True, requires_city_and_country=True,
    ),
    RuleDefinition(
        code="E020", family="ESAN",
        checked_fields=["Name", "Place"],
        entity_type="ENTITY",
        requires_name=True, requires_city_only=True,
    ),
    RuleDefinition(
        code="E010", family="ESAN",
        checked_fields=["Name", "Place"],
        entity_type="ENTITY",
        requires_name=True, requires_country_only=True,
    ),
]


# ── OWS Rule (single class for all ISAN/ESAN) ───────────────────

class OWSRule:
    """Evaluates a rule definition against a customer-watchlist pair.
    Output is opaque — reports which fields the rule checks, not which matched."""

    def __init__(self, definition: RuleDefinition):
        self.defn = definition
        self.rule_code = definition.code
        self.rule_family = definition.family

    def evaluate(self, customer: dict, watchlist_entry: dict,
                 name_threshold: float = 0.75) -> OWSMatchResult | None:
        d = self.defn

        # Entity type filter
        wl_type = watchlist_entry.get("entity_type", "INDIVIDUAL")
        if d.entity_type == "INDIVIDUAL" and wl_type == "ENTITY":
            return None
        if d.entity_type == "ENTITY" and wl_type != "ENTITY":
            return None

        # Name check
        score = 0.0
        if d.requires_name:
            matched, score = _check_name_match(customer, watchlist_entry, name_threshold)
            if not matched:
                return None

        # Place check — opaque: city OR country satisfies "Place"
        if d.requires_place:
            if not (_city_match(customer, watchlist_entry) or
                    _country_match(customer, watchlist_entry)):
                return None

        # ESAN-specific place checks
        if d.requires_city_and_country:
            if not (_city_match(customer, watchlist_entry) and
                    _country_match(customer, watchlist_entry)):
                return None
        if d.requires_city_only:
            if not _city_match(customer, watchlist_entry):
                return None
        if d.requires_country_only:
            if not _country_match(customer, watchlist_entry):
                return None

        # DOB / YOB checks
        if d.requires_dob_exact:
            if not _dob_exact_match(customer, watchlist_entry):
                return None
        if d.requires_yob:
            if not _yob_match(customer, watchlist_entry):
                return None
        if d.requires_dob_similar:
            if not _dob_similar(customer, watchlist_entry):
                return None
        if d.requires_dob_conflict:
            if not _dob_conflict(customer, watchlist_entry):
                return None

        # Rule fires — return opaque result
        return OWSMatchResult(
            customer_id=customer.get("customer_id", ""),
            watchlist_id=watchlist_entry.get("watchlist_id", ""),
            rule_family=self.rule_family,
            rule_code=self.rule_code,
            checked_fields=d.checked_fields,
            match_score=score,
            customer_name=customer.get("name", ""),
            customer_city=customer.get("city", ""),
            customer_country=customer.get("country", ""),
            watchlist_name=watchlist_entry.get("name", ""),
            watchlist_city=watchlist_entry.get("city", ""),
            watchlist_country=watchlist_entry.get("country", ""),
            watchlist_dob=str(watchlist_entry.get("dob", "")) if watchlist_entry.get("dob") else None,
            customer_dob=str(customer.get("dob", "")) if customer.get("dob") else None,
        )


# ── Country Risk Rules (structurally different) ─────────────────

class CountryResidencyRisk:
    """Customer residency country matches high-risk country list (IR001)."""
    rule_code = "IR001"
    rule_family = "COUNTRY_RISK"

    def __init__(self, high_risk_countries: set[str] = None):
        self._high_risk = high_risk_countries or set()

    def evaluate(self, customer, watchlist_entry, name_threshold=0.75):
        country = (customer.get("country") or "").upper().strip()
        if country not in self._high_risk:
            return None
        return OWSMatchResult(
            customer_id=customer.get("customer_id", ""),
            watchlist_id=watchlist_entry.get("watchlist_id", ""),
            rule_family=self.rule_family,
            rule_code=self.rule_code,
            checked_fields=["Residency Country"],
            match_score=1.0,
            customer_name=customer.get("name", ""),
            customer_city=customer.get("city", ""),
            customer_country=customer.get("country", ""),
            watchlist_name=watchlist_entry.get("name", ""),
            watchlist_city=watchlist_entry.get("city", ""),
            watchlist_country=watchlist_entry.get("country", ""),
        )


class CountryNationalityRisk:
    """Customer nationality matches high-risk country list (IN001)."""
    rule_code = "IN001"
    rule_family = "COUNTRY_RISK"

    def __init__(self, high_risk_countries: set[str] = None):
        self._high_risk = high_risk_countries or set()

    def evaluate(self, customer, watchlist_entry, name_threshold=0.75):
        nationality = (customer.get("nationality") or "").upper().strip()
        if nationality not in self._high_risk:
            return None
        return OWSMatchResult(
            customer_id=customer.get("customer_id", ""),
            watchlist_id=watchlist_entry.get("watchlist_id", ""),
            rule_family=self.rule_family,
            rule_code=self.rule_code,
            checked_fields=["Nationality"],
            match_score=1.0,
            customer_name=customer.get("name", ""),
            customer_city=customer.get("city", ""),
            customer_country=customer.get("country", ""),
            watchlist_name=watchlist_entry.get("name", ""),
            watchlist_city=watchlist_entry.get("city", ""),
            watchlist_country=watchlist_entry.get("country", ""),
        )


class CtrpResidencyRisk:
    """Customer city matches a CTRP location (IR101)."""
    rule_code = "IR101"
    rule_family = "COUNTRY_RISK"

    def __init__(self, ctrp_cities: set[str] = None):
        self._ctrp_cities = ctrp_cities or set()

    def evaluate(self, customer, watchlist_entry, name_threshold=0.75):
        city = (customer.get("city") or "").lower().strip()
        if city not in self._ctrp_cities:
            return None
        return OWSMatchResult(
            customer_id=customer.get("customer_id", ""),
            watchlist_id=watchlist_entry.get("watchlist_id", ""),
            rule_family=self.rule_family,
            rule_code=self.rule_code,
            checked_fields=["CTRP City"],
            match_score=1.0,
            customer_name=customer.get("name", ""),
            customer_city=customer.get("city", ""),
            customer_country=customer.get("country", ""),
            watchlist_name=watchlist_entry.get("name", ""),
            watchlist_city=watchlist_entry.get("city", ""),
            watchlist_country=watchlist_entry.get("country", ""),
        )


# ── Rule Registry ────────────────────────────────────────────────

def get_all_rules(high_risk_countries: set[str] = None,
                  ctrp_cities: set[str] = None) -> list:
    """Return all OWS rules with configured risk data."""
    hr = high_risk_countries or set()
    ctrp = ctrp_cities or set()

    rules = [OWSRule(defn) for defn in RULE_DEFINITIONS]
    rules.extend([
        CountryResidencyRisk(hr),
        CountryNationalityRisk(hr),
        CtrpResidencyRisk(ctrp),
    ])
    return rules
