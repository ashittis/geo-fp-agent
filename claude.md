# GEO False Positive Agent — Redesign Strategy

## Document Purpose

This document describes the implementation strategy for evolving the GEO False Positive Agent from a prototype with CSV files and demo test cases into a realistic, event-driven sanctions screening system with a simulated OWS (Oracle Watchlist Screening) layer.

**No existing pipeline logic will be removed or degraded.** The 8-node Geo Agent pipeline (N-02 through N-09), the XGBoost model, the decision thresholds, the feature vector, and the historical memory system all remain intact.

---

## 1. Current State Summary

### What exists today

| Component | Status | Notes |
|-----------|--------|-------|
| GeoAgent orchestrator | Working | `agents/geo_agent.py` — processes `OWSAlert` through 8 nodes |
| N-02 Normalisation | Working | `modules/normalization.py` — 150+ country mappings |
| N-03 Geocoding | Working | `modules/geocoder.py` — LRU cache, ~500 cities |
| N-04 Distance | Working | `modules/distance_calc.py` — Haversine |
| N-05 Geo Rules | Working | `modules/geo_rules.py` — 10 binary rules |
| N-06 Feature Builder | Working | `modules/feature_builder.py` — 11D vector |
| N-07 Case Memory | Working | `modules/case_memory.py` — dual-strategy k-NN |
| N-08 XGBoost | Working | `models/xgboost_geo_model.pkl` — AUC 0.9981 |
| N-09 Decision Engine | Working | `modules/decision_engine.py` — 3-tier thresholds |
| PostgreSQL schema | Working | `db/schema.sql` — 7 tables with indexes |
| DB queries | Working | `db/queries.py` — 20+ parameterised queries |
| Alert service | Working | `services/alert_service.py` — alert lifecycle |
| Seed data | Working | `db/seed_data.py` — 5000 customers, 1500 watchlist |

### What is broken

| Problem | Current Behaviour | Required Behaviour |
|---------|-------------------|-------------------|
| Address change detection | Manual call to `detect_address_change_and_alert()` | Automatic detection via DB polling or event trigger |
| Demo test cases | `_run_test_cases()` prints TEST CASE 1, 2, 3 | Production-style output with customer IDs |
| main.py | Demo runner with hardcoded scenarios | Event-based monitoring service |
| OWS layer | Does not exist | Simulated OWS rules engine generates alerts |
| Alert generation | Simple name matching only | Multi-rule matching (ISAN, ESAN, Country Risk) |

---

## 2. Target Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    main.py (Event Monitor)                   │
│                                                             │
│  python main.py → starts polling loop                       │
│  Polls customers table for address changes every N seconds  │
└─────────────────────┬───────────────────────────────────────┘
                      │ address change detected
                      ▼
┌─────────────────────────────────────────────────────────────┐
│              OWS Rules Engine (NEW)                          │
│              ows/engine.py                                   │
│                                                             │
│  Input: customer record (old address, new address)          │
│                                                             │
│  Matching Rules Applied:                                    │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────────┐    │
│  │ ISAN Rules   │ │ ESAN Rules   │ │ Country Risk     │    │
│  │ A,B,D,E,G,H, │ │ A,B,C        │ │ IR00n, IN00n,    │    │
│  │ J,K,M,N      │ │              │ │ IR10n            │    │
│  └──────┬───────┘ └──────┬───────┘ └──────┬───────────┘    │
│         └────────────────┼────────────────┘                 │
│                          ▼                                  │
│  Output: list of OWSAlert records with rule_code attached   │
└─────────────────────┬───────────────────────────────────────┘
                      │ alerts inserted into DB
                      ▼
┌─────────────────────────────────────────────────────────────┐
│              GEO Intelligence Agent (UNCHANGED)             │
│              agents/geo_agent.py                            │
│                                                             │
│  N-02 → N-03 → N-04 → N-05 → N-06 → N-07 → N-08 → N-09  │
│                                                             │
│  Feature Vector: 11D                                        │
│  Model: XGBoost (xgboost_geo_model.pkl)                    │
│  Thresholds: <0.30 suppress | 0.30–0.60 review | >0.60 esc │
└─────────────────────┬───────────────────────────────────────┘
                      │ decision made
                      ▼
┌─────────────────────────────────────────────────────────────┐
│              Post-Decision Storage                           │
│                                                             │
│  alerts.status → SUPPRESSED / REVIEW / ESCALATED           │
│  historical_cases → new row inserted                        │
│  Future N-07 lookups benefit from accumulated history       │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. New Components

### 3.1 OWS Rules Engine

**Location:** `ows/engine.py`, `ows/rules.py`, `ows/models.py`

**Purpose:** Simulate Oracle Watchlist Screening. Given a customer with an address change, search the watchlist using realistic matching rules and produce structured alerts.

#### 3.1.1 OWS Data Model (`ows/models.py`)

```python
@dataclass
class OWSMatchResult:
    customer_id: str
    watchlist_id: str
    rule_family: str        # "ISAN", "ESAN", "COUNTRY_RISK"
    rule_code: str          # "ISAN_A", "ESAN_B", "IR001", etc.
    match_fields: dict      # which fields matched and how
    match_score: float      # 0.0–1.0 confidence of the name/field match
    customer_name: str
    customer_city: str
    customer_country: str
    watchlist_name: str
    watchlist_city: str
    watchlist_country: str
    watchlist_dob: str | None
    customer_dob: str | None
```

#### 3.1.2 Rule Definitions (`ows/rules.py`)

Each rule is a class implementing a common interface:

```python
class OWSRule(ABC):
    rule_code: str
    rule_family: str

    @abstractmethod
    def evaluate(self, customer: dict, watchlist_entry: dict) -> OWSMatchResult | None:
        """Return a match result if the rule fires, else None."""
```

**Individual Sanctions Rules (ISAN):**

| Code | Match Logic |
|------|-------------|
| ISAN_A | Name fuzzy match + City match + DOB exact match |
| ISAN_B | Name fuzzy match + Country match + DOB exact match |
| ISAN_D | Name fuzzy match + City match + YOB match |
| ISAN_E | Name fuzzy match + Country match + YOB match |
| ISAN_G | Name fuzzy match + City match + DOB similar (±2 years) |
| ISAN_H | Name fuzzy match + Country match + DOB similar (±2 years) |
| ISAN_J | Name fuzzy match + City match + YOB match + DOB conflict |
| ISAN_K | Name fuzzy match + Country match + YOB match + DOB conflict |
| ISAN_M | Name fuzzy match + City match only |
| ISAN_N | Name fuzzy match + Country match only |

**Entity Sanctions Rules (ESAN):**

| Code | Match Logic |
|------|-------------|
| ESAN_A | Entity name fuzzy match + City match + Country match |
| ESAN_B | Entity name fuzzy match + City match |
| ESAN_C | Entity name fuzzy match + Country match |

**Country Risk Rules:**

| Code | Match Logic |
|------|-------------|
| IR001–IR005 | Customer residency country matches high-risk country list |
| IN001–IN005 | Customer nationality matches high-risk country list |
| IR101–IR105 | Customer city matches CTRP location |

**Name matching** will use fuzzy string similarity (existing TF-IDF + Levenshtein from `feature_builder.py`) with a configurable threshold (default: 0.75). This reuses the address similarity logic already in the system.

#### 3.1.3 OWS Engine (`ows/engine.py`)

```python
class OWSEngine:
    def __init__(self, db_pool, rules: list[OWSRule] = None):
        """Initialize with database connection and rule set."""

    def screen_customer(self, customer_id: str) -> list[OWSMatchResult]:
        """
        1. Load customer record from DB
        2. Load all watchlist entries
        3. Apply each rule against each watchlist entry
        4. Return list of matches (alerts to generate)
        """

    def generate_alerts(self, matches: list[OWSMatchResult]) -> list[str]:
        """
        Insert each match as a new alert row in the alerts table.
        Returns list of alert IDs.
        """
```

**Performance note:** Watchlist scanning will be optimized with pre-filtering. Before applying expensive fuzzy matching, the engine will:
1. Filter by country/city when the rule requires geographic match
2. Use SQL `ILIKE` for initial name candidates
3. Apply fuzzy matching only on the filtered set

This keeps the simulation realistic without making it impractically slow on 1500 watchlist entries.

### 3.2 Address Change Monitor

**Location:** `services/monitor.py`

**Purpose:** Replace the manual `detect_address_change_and_alert()` call with an automated polling loop.

#### 3.2.1 Detection Mechanism

The customers table already has `previous_address`, `previous_city`, `previous_country` columns (set by `update_customer_address()` in `db/queries.py`). We will add a new column:

```sql
ALTER TABLE customers ADD COLUMN address_change_detected_at TIMESTAMP;
ALTER TABLE customers ADD COLUMN address_change_processed BOOLEAN DEFAULT FALSE;
```

When a customer address is updated (via `update_customer_address()`), the query already preserves the old address. We will also set `address_change_detected_at = NOW()` and `address_change_processed = FALSE`.

The monitor polls for unprocessed changes:

```sql
SELECT * FROM customers
WHERE address_change_processed = FALSE
  AND address_change_detected_at IS NOT NULL
ORDER BY address_change_detected_at ASC
LIMIT 50;
```

#### 3.2.2 Monitor Loop (`services/monitor.py`)

```python
class AddressChangeMonitor:
    def __init__(self, db_pool, ows_engine: OWSEngine, geo_agent: GeoAgent,
                 poll_interval: float = 5.0):
        """Initialize monitor with all dependencies."""

    def start(self):
        """
        Main loop:
        1. Poll for unprocessed address changes
        2. For each change:
           a. Log the change detection (production-style output)
           b. Run OWS screening → generate alerts
           c. For each alert: run GeoAgent pipeline
           d. Log decisions
           e. Mark address change as processed
        3. Sleep for poll_interval seconds
        4. Repeat
        """

    def stop(self):
        """Graceful shutdown via signal handler."""
```

#### 3.2.3 Simulating Address Changes

To make the system testable without requiring manual SQL, we will add a utility:

**Location:** `services/simulator.py`

```python
class AddressChangeSimulator:
    def simulate_random_change(self) -> str:
        """Pick a random customer, assign a new random address, return customer_id."""

    def simulate_specific_change(self, customer_id: str, new_city: str,
                                  new_country: str) -> None:
        """Update a specific customer's address."""
```

This replaces the hardcoded test cases. The simulator uses `update_customer_address()` which triggers the detection mechanism.

### 3.3 Revised main.py

**Purpose:** Production-style entry point.

```python
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", action="store_true", help="Seed database and exit")
    parser.add_argument("--simulate", type=int, default=0,
                        help="Simulate N random address changes then monitor")
    parser.add_argument("--poll-interval", type=float, default=5.0,
                        help="Seconds between monitor polls")
    args = parser.parse_args()

    # Initialize DB, OWS engine, GeoAgent
    # If --seed: seed and exit
    # If --simulate N: create N address changes
    # Start monitor loop

if __name__ == "__main__":
    main()
```

**Console output format:**

```
═══════════════════════════════════════════════════════
  GEO FALSE POSITIVE AGENT v2.0
  Monitoring customer address changes...
═══════════════════════════════════════════════════════

[2026-03-09 14:22:01] Address change detected

  Customer ID : 6411d3ea-b2c1-4f8a-9e12-3a5b7c8d9e0f
  Name        : Aisha Malik
  Old Address : Mazar-i-Sharif, AF
  New Address : Lucknow, IN

[2026-03-09 14:22:01] OWS Screening

  Rules evaluated : 23
  Matches found   : 10
  Rules triggered : ISAN_M, ISAN_N, ISAN_E, IR001

[2026-03-09 14:22:01] GEO Pipeline — Alert 1/10

  Customer  : Aisha Malik (Lucknow, IN)
  Watchlist  : Abdul Malik (Kabul, AF)
  Rule       : ISAN_N (country match only)
  Distance   : 1758.4 km
  Probability: 0.0007
  Decision   : FALSE POSITIVE → SUPPRESS

  Explanation:
    - Large geographic distance (1758 km)
    - Known AF→IN migration corridor (diaspora=0.35)
    - 20 similar past cases all false positives (hist_sim=1.0)
    - No CTRP involvement

[2026-03-09 14:22:02] GEO Pipeline — Alert 2/10
  ...

[2026-03-09 14:22:03] Summary

  Total alerts  : 10
  Suppressed    : 8
  Review        : 2
  Escalated     : 0
  Processing time: 1.42s

───────────────────────────────────────────────────────
  Waiting for next address change... (poll: 5s)
───────────────────────────────────────────────────────
```

---

## 4. Database Schema Changes

### 4.1 Customers Table — New Columns

```sql
ALTER TABLE customers
  ADD COLUMN dob DATE,
  ADD COLUMN yob INTEGER GENERATED ALWAYS AS (EXTRACT(YEAR FROM dob)) STORED,
  ADD COLUMN nationality VARCHAR(5),
  ADD COLUMN address_change_detected_at TIMESTAMP,
  ADD COLUMN address_change_processed BOOLEAN DEFAULT FALSE;
```

DOB and nationality are needed for OWS rules (ISAN_A through ISAN_K require DOB/YOB matching; IN00n rules require nationality).

### 4.2 Watchlist Table — New Columns

```sql
ALTER TABLE watchlist
  ADD COLUMN dob DATE,
  ADD COLUMN yob INTEGER GENERATED ALWAYS AS (EXTRACT(YEAR FROM dob)) STORED,
  ADD COLUMN entity_type VARCHAR(20) DEFAULT 'INDIVIDUAL',
  ADD COLUMN list_source VARCHAR(50);
```

Entity type distinguishes individuals from organizations (needed for ISAN vs ESAN rule selection).

### 4.3 Alerts Table — New Columns

```sql
ALTER TABLE alerts
  ADD COLUMN rule_family VARCHAR(20),
  ADD COLUMN rule_code VARCHAR(20),
  ADD COLUMN match_fields JSONB,
  ADD COLUMN match_score FLOAT;
```

This records which OWS rule generated the alert, enabling analysis of which rules produce the most false positives.

### 4.4 Country Risk Table (NEW)

```sql
CREATE TABLE IF NOT EXISTS country_risk (
    country_code VARCHAR(5) PRIMARY KEY,
    risk_level VARCHAR(10) NOT NULL,        -- HIGH, MEDIUM
    risk_category VARCHAR(30) NOT NULL,     -- SANCTIONS, AML, TERRORISM
    list_source VARCHAR(50)
);
```

This replaces hardcoded country lists and supports the IR00n/IN00n OWS rules.

### 4.5 Seed Data Updates

`db/seed_data.py` will be extended:

- **Customers:** Add DOB (random, age 18–80) and nationality (based on country) during seeding
- **Watchlist:** Add DOB (random, some NULL to test partial-match rules), entity_type (90% INDIVIDUAL, 10% ENTITY)
- **Country risk:** Seed ~15 high-risk countries (AF, IR, KP, SY, IQ, YE, SO, LY, SD, CU, VE, MM, BY, RU, LB)

---

## 5. Changes to Existing Files

### 5.1 Files That Will NOT Change

These files are the core pipeline and must remain untouched:

| File | Reason |
|------|--------|
| `modules/normalization.py` | N-02 works correctly |
| `modules/geocoder.py` | N-03 works correctly |
| `modules/distance_calc.py` | N-04 works correctly |
| `modules/geo_rules.py` | N-05 works correctly |
| `modules/feature_builder.py` | N-06 works correctly |
| `modules/decision_engine.py` | N-09 works correctly |
| `models/xgboost_geo_model.pkl` | Trained model — must not retrain |
| `data/city_coordinates.csv` | Reference data |
| `data/ctrp_locations.csv` | Reference data |
| `data/migration_matrix.csv` | Reference data |

### 5.2 Files That Will Change Minimally

| File | Change | Impact |
|------|--------|--------|
| `agents/geo_agent.py` | Add `rule_code` field to `OWSAlert` dataclass. No pipeline logic changes. | Low — additive only |
| `modules/case_memory.py` | No logic changes. May add `rule_code` to stored case metadata for richer history. | Low |
| `db/schema.sql` | Add columns per Section 4. Add `country_risk` table. | Medium — schema migration |
| `db/queries.py` | Add queries for: address change polling, country risk lookup, enhanced alert insertion with rule metadata. Existing queries untouched. | Medium — additive only |
| `db/seed_data.py` | Extend customer/watchlist seeding with DOB, nationality, entity_type. Existing seeding logic preserved. | Medium |
| `db/connection.py` | No changes expected. | None |
| `services/alert_service.py` | Refactor `detect_address_change_and_alert()` to delegate to OWS engine instead of doing simple name matching. The function signature may change but downstream behavior is preserved. | Medium |

### 5.3 Files That Will Be Replaced

| File | Replacement |
|------|-------------|
| `main.py` | Rewritten as event monitor (see Section 3.3). Legacy CSV mode (`--csv`) removed. `--seed` mode preserved. |

### 5.4 New Files

| File | Purpose |
|------|---------|
| `ows/__init__.py` | Package init |
| `ows/engine.py` | OWS screening engine |
| `ows/rules.py` | Rule definitions (ISAN, ESAN, Country Risk) |
| `ows/models.py` | OWS data models |
| `services/monitor.py` | Address change polling monitor |
| `services/simulator.py` | Address change simulator for testing |

---

## 6. Implementation Phases

### Phase A — Database Schema Migration (Estimated changes: ~100 lines)

1. Update `db/schema.sql` with new columns and `country_risk` table
2. Add new queries to `db/queries.py`:
   - `poll_address_changes()`
   - `mark_address_change_processed()`
   - `get_country_risk()`
   - `insert_alert_with_rule()`
3. Update `db/seed_data.py` to seed DOB, nationality, entity_type, country_risk
4. Test: `python main.py --seed` still works

### Phase B — OWS Rules Engine (Estimated changes: ~500 lines)

1. Create `ows/` package
2. Implement `OWSMatchResult` dataclass
3. Implement `OWSRule` base class and all rule implementations:
   - 10 ISAN rules
   - 3 ESAN rules
   - 3 Country Risk rule families
4. Implement `OWSEngine` with watchlist scanning and alert generation
5. Test: OWS engine can take a customer and produce realistic matches

### Phase C — Address Change Monitor (Estimated changes: ~150 lines)

1. Create `services/monitor.py` with polling loop
2. Create `services/simulator.py` for test address changes
3. Wire OWS engine → alert generation → GeoAgent pipeline
4. Test: Simulated address change flows through entire system

### Phase D — Rewrite main.py (Estimated changes: ~100 lines)

1. Replace demo runner with event monitor entry point
2. Implement production-style console output format
3. Add `--simulate` flag for creating test scenarios
4. Remove all TEST CASE references
5. Test: `python main.py --simulate 3` produces realistic output

### Phase E — Integration Testing

1. End-to-end test: address change → OWS → Geo Agent → decision
2. Verify historical memory still accumulates correctly
3. Verify XGBoost predictions are identical to current system
4. Verify decision thresholds produce same outcomes for same inputs

---

## 7. Preserved Guarantees

These properties of the current system will remain true after redesign:

1. **Feature vector is 11-dimensional** — `[distance_km, distance_norm, country_match, city_match, region_match, diaspora_probability, ctrp_triggered, historical_fp_similarity, address_similarity, border_proximity, metro_cluster_match]`

2. **XGBoost model is not retrained** — same `xgboost_geo_model.pkl` is loaded and used

3. **Decision thresholds are unchanged** — `<0.30 suppress`, `0.30–0.60 review`, `>0.60 escalate`

4. **Historical case memory works identically** — dual-strategy k-NN with temporal isolation, 0.6/0.4 weighting

5. **SHAP explanations still generated** — `decision_engine.py` contribution maps unchanged

6. **Pipeline node ordering preserved** — N-02 → N-03 → N-04 → N-05 → N-06 → N-07 → N-08 → N-09

7. **All reference data preserved** — city_coordinates, ctrp_locations, migration_matrix CSVs remain as seed sources

---

## 8. Risk Mitigation

| Risk | Mitigation |
|------|-----------|
| OWS rules generate too many alerts (perf) | Pre-filter watchlist by country/city before fuzzy matching. Batch processing with configurable limits. |
| Schema migration breaks existing queries | All schema changes are additive (new columns, new table). No existing columns removed or renamed. |
| Monitor loop resource usage | Configurable poll interval. Graceful shutdown via SIGINT handler. Connection pooling already exists. |
| OWS rule logic incorrect | Each rule is independently testable. Rule output feeds into existing pipeline which has its own validation. |
| main.py rewrite loses functionality | `--seed` mode preserved. CSV mode intentionally dropped as PostgreSQL is now required. |

---

## 9. Dependency Changes

No new Python packages required. The system already has:
- `psycopg2` — PostgreSQL
- `xgboost` — ML model
- `scikit-learn` — TF-IDF, cosine similarity
- `numpy` — numerical operations
- `Levenshtein` / `difflib` — string matching (used by OWS rules)

---

## 10. Summary of Changes

```
UNCHANGED (core pipeline):
  modules/normalization.py
  modules/geocoder.py
  modules/distance_calc.py
  modules/geo_rules.py
  modules/feature_builder.py
  modules/decision_engine.py
  models/xgboost_geo_model.pkl
  data/*.csv

MODIFIED (additive changes):
  agents/geo_agent.py          — add rule_code to OWSAlert
  modules/case_memory.py       — optional rule_code in metadata
  db/schema.sql                — new columns + country_risk table
  db/queries.py                — new queries (existing preserved)
  db/seed_data.py              — extended seeding
  services/alert_service.py    — delegate to OWS engine

REPLACED:
  main.py                      — event monitor instead of demo runner

NEW:
  ows/__init__.py
  ows/engine.py                — OWS screening engine
  ows/rules.py                 — ISAN, ESAN, Country Risk rules
  ows/models.py                — OWS data models
  services/monitor.py          — address change polling
  services/simulator.py        — test address change generator
```

---

## Approval Gate

**This document is the strategy. No code will be written until you review and approve this plan.**

Once approved, implementation proceeds in order: Phase A → B → C → D → E.
