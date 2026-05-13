"""
OWS Rule Definitions

Simulates Oracle Watchlist Screening rules using realistic numbered codes.

Each rule defines a SET of fields it checks (Name, Place, DOB, etc.) and fires
if sufficient fields match. The output is OPAQUE — it says "rule I050 fired"
but does NOT report which specific field caused the match.

This mirrors real OWS behavior where the L1 analyst only knows the rule code
and what fields the rule inspects, but not which one triggered it.
"""

from dataclasses import dataclass, field
from datetime import date

import config
from utils.string_similarity import name_similarity as _name_similarity, normalize_text as _norm
from .models import OWSMatchResult, RuleEvalTrace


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
    c = _norm(customer.get("city") or "")
    w = _norm(watchlist.get("city") or "")
    return c != "" and c == w


def _country_match(customer: dict, watchlist: dict) -> bool:
    c = _norm(customer.get("country") or "")
    w = _norm(watchlist.get("country") or "")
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


def _dob_similar(customer: dict, watchlist: dict, tolerance_years: int = config.DOB_TOLERANCE_YEARS) -> bool:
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
        return OWSMatchResult(  # type: ignore[return-value]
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
            customer_street=customer.get("street", ""),
            customer_building=customer.get("house_or_building", ""),
            customer_district=customer.get("district", ""),
            customer_postal=customer.get("postal_code", ""),
            watchlist_street=watchlist_entry.get("street", ""),
            watchlist_building=watchlist_entry.get("house_or_building", ""),
            watchlist_district=watchlist_entry.get("district", ""),
            watchlist_postal=watchlist_entry.get("postal_code", ""),
        )

    def evaluate_with_trace(self, customer: dict, watchlist_entry: dict) -> RuleEvalTrace:
        """Evaluate this rule and return a full field-by-field trace regardless of outcome."""
        d = self.defn
        _, name_score = _check_name_match(customer, watchlist_entry, 0.0)
        name_passed = name_score >= 0.75

        city_ok    = _city_match(customer, watchlist_entry)
        country_ok = _country_match(customer, watchlist_entry)

        checks: dict = {
            "name_score":   round(name_score, 3),
            "name_passed":  name_passed,
            "city_match":   city_ok,
            "country_match": country_ok,
        }
        if d.requires_dob_exact:
            checks["dob_exact"] = _dob_exact_match(customer, watchlist_entry)
        if d.requires_yob:
            checks["yob_match"] = _yob_match(customer, watchlist_entry)
        if d.requires_dob_similar:
            checks["dob_similar"] = _dob_similar(customer, watchlist_entry)
        if d.requires_dob_conflict:
            checks["dob_conflict"] = _dob_conflict(customer, watchlist_entry)

        passed = self.evaluate(customer, watchlist_entry, 0.75) is not None
        return RuleEvalTrace(
            rule_code=self.rule_code,
            rule_family=self.rule_family,
            watchlist_name=watchlist_entry.get("name", ""),
            watchlist_city=watchlist_entry.get("city", ""),
            watchlist_country=watchlist_entry.get("country", ""),
            field_checks=checks,
            passed=passed,
        )


# ── Country Risk Rules (structurally different) ─────────────────

class CountryResidencyRisk:
    """Customer residency country matches high-risk country list (IR001)."""
    rule_code = "IR001"
    rule_family = "COUNTRY_RISK"

    def __init__(self, high_risk_countries: set[str] = None):
        self._high_risk = high_risk_countries or set()

    def evaluate(self, customer, watchlist_entry, name_threshold=0.75):
        country = _norm(customer.get("country") or "").upper()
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
            customer_street=customer.get("street", ""),
            customer_building=customer.get("house_or_building", ""),
            customer_district=customer.get("district", ""),
            customer_postal=customer.get("postal_code", ""),
        )


    def evaluate_with_trace(self, customer: dict, watchlist_entry: dict) -> RuleEvalTrace:
        country = _norm(customer.get("country") or "").upper()
        risk_hit = country in self._high_risk
        return RuleEvalTrace(
            rule_code=self.rule_code, rule_family=self.rule_family,
            watchlist_name="", watchlist_city="", watchlist_country="",
            field_checks={"residency_country": country, "is_high_risk": risk_hit},
            passed=risk_hit,
        )


class CountryNationalityRisk:
    """Customer nationality matches high-risk country list (IN001)."""
    rule_code = "IN001"
    rule_family = "COUNTRY_RISK"

    def __init__(self, high_risk_countries: set[str] = None):
        self._high_risk = high_risk_countries or set()

    def evaluate(self, customer, watchlist_entry, name_threshold=0.75):
        nationality = _norm(customer.get("nationality") or "").upper()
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
            customer_street=customer.get("street", ""),
            customer_building=customer.get("house_or_building", ""),
            customer_district=customer.get("district", ""),
            customer_postal=customer.get("postal_code", ""),
        )


    def evaluate_with_trace(self, customer: dict, watchlist_entry: dict) -> RuleEvalTrace:
        nationality = _norm(customer.get("nationality") or "").upper()
        risk_hit = nationality in self._high_risk
        return RuleEvalTrace(
            rule_code=self.rule_code, rule_family=self.rule_family,
            watchlist_name="", watchlist_city="", watchlist_country="",
            field_checks={"nationality": nationality or "N/A", "is_high_risk": risk_hit},
            passed=risk_hit,
        )


class CtrpResidencyRisk:
    """Customer city matches a CTRP location (IR101)."""
    rule_code = "IR101"
    rule_family = "COUNTRY_RISK"

    def __init__(self, ctrp_cities: set[str] = None):
        self._ctrp_cities = ctrp_cities or set()

    def evaluate(self, customer, watchlist_entry, name_threshold=0.75):
        city = _norm(customer.get("city") or "").lower()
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
            customer_street=customer.get("street", ""),
            customer_building=customer.get("house_or_building", ""),
            customer_district=customer.get("district", ""),
            customer_postal=customer.get("postal_code", ""),
        )


    def evaluate_with_trace(self, customer: dict, watchlist_entry: dict) -> RuleEvalTrace:
        city = _norm(customer.get("city") or "").lower()
        ctrp_hit = city in self._ctrp_cities
        return RuleEvalTrace(
            rule_code=self.rule_code, rule_family=self.rule_family,
            watchlist_name="", watchlist_city="", watchlist_country="",
            field_checks={"customer_city": customer.get("city", "N/A"), "is_ctrp_city": ctrp_hit},
            passed=ctrp_hit,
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
