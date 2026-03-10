# GEO False Positive Agent — Current System Status (Phase 2)

> **Last Updated:** 2026-03-10
> **Branch:** `feature/postgres-integration`
> **Status:** Fully operational (Phase 2 — OWS Rules Engine + Event-Driven Monitor)

---

## Table of Contents

1. [What Changed from Phase 1 to Phase 2](#1-what-changed-from-phase-1-to-phase-2)
2. [New Architecture Overview](#2-new-architecture-overview)
3. [OWS Rules Engine — How Alerts Are Now Generated](#3-ows-rules-engine--how-alerts-are-now-generated)
4. [Address Change Monitor — Event-Driven Processing](#4-address-change-monitor--event-driven-processing)
5. [The 8-Node Pipeline — Unchanged](#5-the-8-node-pipeline--unchanged)
6. [Database Layer — Schema Changes](#6-database-layer--schema-changes)
7. [Complete End-to-End Example (Phase 2)](#7-complete-end-to-end-example-phase-2)
8. [File Map (Phase 2)](#8-file-map-phase-2)
9. [Key Thresholds & Constants](#9-key-thresholds--constants)
10. [How to Run the System](#10-how-to-run-the-system)

---

## 1. What Changed from Phase 1 to Phase 2

### Phase 1 Problems (Now Fixed)

| Problem | Phase 1 Behaviour | Phase 2 Behaviour |
|---------|-------------------|-------------------|
| **Address change detection** | Manual call to `detect_address_change_and_alert()` | Automatic detection via DB polling (`address_change_processed` column) |
| **Alert generation** | Simple exact name matching only | OWS Rules Engine with 11 realistic numbered rules (I050, I040, I030, etc.) |
| **OWS layer** | Did not exist | Full simulated OWS with ISAN, ESAN, and Country Risk rule families |
| **Rule transparency** | N/A — no rules existed | Opaque rules (like real OWS) — rule says "checks Name, Place, DOB" but doesn't tell you which field caused the match |
| **main.py** | Demo runner with TEST CASE 1, 2, 3 | Event-based monitoring service with `--simulate`, `--seed`, `--poll-interval` flags |
| **Test cases** | Hardcoded `_run_test_cases()` | Address change simulator (`services/simulator.py`) generates realistic test scenarios |
| **Console output** | Development debug format | Production-style output with timestamps, customer IDs, rule codes, decisions |

### What Did NOT Change

| Component | Status | Notes |
|-----------|--------|-------|
| N-02 Normalisation | **Unchanged** | `modules/normalization.py` — 150+ country mappings |
| N-03 Geocoding | **Unchanged** | `modules/geocoder.py` — LRU cache, ~500 cities |
| N-04 Distance | **Unchanged** | `modules/distance_calc.py` — Haversine formula |
| N-05 Geo Rules | **Unchanged** | `modules/geo_rules.py` — 10 binary rules |
| N-06 Feature Builder | **Unchanged** | `modules/feature_builder.py` — 11D vector |
| N-07 Case Memory | **Unchanged** | `modules/case_memory.py` — dual-strategy k-NN |
| N-08 XGBoost | **Unchanged** | `models/xgboost_geo_model.pkl` — AUC 0.9981 |
| N-09 Decision Engine | **Unchanged** | `modules/decision_engine.py` — 3-tier thresholds |
| Feature vector | **Unchanged** | 11 dimensions, same order, same ranges |
| Decision thresholds | **Unchanged** | <0.30 suppress, 0.30–0.60 review, >0.60 escalate |
| Historical memory | **Unchanged** | 0.6/0.4 weighting, temporal isolation |

---

## 2. New Architecture Overview

### Phase 1 Architecture (Before)

```
Manual call to detect_address_change_and_alert()
    ↓
Simple name match against watchlist (exact name only)
    ↓
Create alerts
    ↓
GEO Agent Pipeline (N-02 → N-09)
    ↓
Decision
```

### Phase 2 Architecture (Now)

```
┌─────────────────────────────────────────────────────────────┐
│                    main.py (Event Monitor)                   │
│                                                             │
│  python main.py → starts polling loop                       │
│  Polls customers table for address changes every N seconds  │
│  OR: python main.py --simulate 3 --no-monitor               │
└─────────────────────┬───────────────────────────────────────┘
                      │ address change detected
                      │ (address_change_processed = FALSE)
                      ▼
┌─────────────────────────────────────────────────────────────┐
│              OWS Rules Engine (NEW)                          │
│              ows/engine.py                                   │
│                                                             │
│  Input: customer record (new address, DOB, nationality)     │
│                                                             │
│  Step 1: Pre-filter watchlist by name (ILIKE)               │
│  Step 2: Apply each rule against each candidate             │
│                                                             │
│  ┌──────────────┐ ┌──────────────┐ ┌──────────────────┐    │
│  │ ISAN Rules   │ │ ESAN Rules   │ │ Country Risk     │    │
│  │ I050, I040,  │ │ E030, E020,  │ │ IR001, IN001,    │    │
│  │ I030, I020,  │ │ E010         │ │ IR101            │    │
│  │ I010         │ │              │ │                  │    │
│  └──────┬───────┘ └──────┬───────┘ └──────┬───────────┘    │
│         └────────────────┼────────────────┘                 │
│                          ▼                                  │
│  Output: list of OWSMatchResult with rule_code              │
│  NOTE: Output is OPAQUE — says which fields the rule        │
│  checks, NOT which field caused the match                   │
└─────────────────────┬───────────────────────────────────────┘
                      │ alerts inserted into DB (with rule metadata)
                      ▼
┌─────────────────────────────────────────────────────────────┐
│              GEO Intelligence Agent (UNCHANGED)             │
│              agents/geo_agent.py                            │
│                                                             │
│  N-02 → N-03 → N-04 → N-05 → N-06 → N-07 → N-08 → N-09  │
│                                                             │
│  Feature Vector: 11D (same as Phase 1)                      │
│  Model: XGBoost (xgboost_geo_model.pkl) (same as Phase 1)  │
│  Thresholds: <0.30 suppress | 0.30–0.60 review | >0.60 esc │
└─────────────────────┬───────────────────────────────────────┘
                      │ decision made
                      ▼
┌─────────────────────────────────────────────────────────────┐
│              Post-Decision Storage (UNCHANGED)              │
│                                                             │
│  alerts.status → SUPPRESSED / REVIEW / ESCALATED           │
│  historical_cases → new row inserted with full feature vec  │
│  address_change_processed → TRUE (won't re-process)        │
│  Future N-07 lookups benefit from accumulated history       │
└─────────────────────────────────────────────────────────────┘
```

---

## 3. OWS Rules Engine — How Alerts Are Now Generated

### The Problem OWS Solves (and Creates)

In real sanctions screening, **OWS (Oracle Watchlist Screening)** is the system that generates alerts. It compares customer data against watchlist entries using numbered rules. Each rule checks a combination of fields (Name, Place, DOB, etc.) and fires if enough fields match.

**The critical design property:** OWS rules are **opaque**. When rule `I050` fires, the output says:

> "Rule I050 fired. This rule checks: Name, Place, DOB."

It does NOT say:

> "Rule I050 fired because city matched."

The L1 analyst sees the rule code and knows what fields the rule *could* have checked, but not which specific field caused the match. This is exactly why the Geo Agent pipeline exists — to add geographic intelligence on top of these blind matches.

### Rule Definitions (`ows/rules.py`)

**11 total rules across 3 families:**

#### ISAN Rules — Individual Sanctions (5 rules)

These apply to watchlist entries with `entity_type = 'INDIVIDUAL'`. They require a fuzzy name match (≥0.75 similarity) plus additional field matches.

| Code | Checked Fields | Internal Logic (not visible to L1) |
|------|---------------|-------------------------------------|
| **I050** | Name, Place, DOB | Name fuzzy match + (city OR country) + DOB exact match |
| **I040** | Name, Place, YOB | Name fuzzy match + (city OR country) + Year of birth match |
| **I030** | Name, Place, DOB, DOB Diff | Name fuzzy match + (city OR country) + DOB within ±2 years |
| **I020** | Name, Place, YOB, DOB Diff | Name fuzzy match + (city OR country) + YOB match + DOB conflict |
| **I010** | Name, Place | Name fuzzy match + (city OR country) — broadest rule, most FPs |

**Key insight:** `I010` is the broadest rule and generates the most false positives. It fires whenever a name matches AND the customer shares either a city or country with a watchlist entry. This is the exact scenario where the Geo Agent adds the most value.

**"Place" is opaque:** Old Phase 1 had separate rules for city-match vs country-match (ISAN_A vs ISAN_B). Phase 2 merges these into a single "Place" concept — the rule fires if *either* city or country matches, and the consumer doesn't know which one.

**Example of the same rule firing for different reasons:**

- **Case 1:** Abdul Rahman moves to Damascus, SY. Watchlist has Abdul Rahman in Damascus, SY. Rule I010 fires because **city = Damascus AND country = SY**.
- **Case 2:** Abdul Rahman gets EU citizenship and moves to Berlin, DE. Watchlist has Abdul Rahman in Damascus, SY. Rule I050 fires because **name matches + DOB matches** — even though city and country are completely different now. The L1 analyst just sees "I050 — checks Name, Place, DOB" and has no idea if Place even contributed.

This is the fundamental disadvantage of OWS that the Geo Agent pipeline addresses.

#### ESAN Rules — Entity Sanctions (3 rules)

These apply to watchlist entries with `entity_type = 'ENTITY'` (organizations, not individuals).

| Code | Checked Fields | Internal Logic |
|------|---------------|----------------|
| **E030** | Name, Place | Entity name fuzzy + city AND country both match |
| **E020** | Name, Place | Entity name fuzzy + city match |
| **E010** | Name, Place | Entity name fuzzy + country match |

#### Country Risk Rules (3 rules)

These fire based on the customer's country/nationality/city alone. They don't require a specific watchlist pairing.

| Code | Checked Fields | Logic |
|------|---------------|-------|
| **IR001** | Residency Country | Customer's country is in the high-risk list (AF, IR, KP, SY, etc.) |
| **IN001** | Nationality | Customer's nationality is in the high-risk list |
| **IR101** | CTRP City | Customer's city is a counter-terrorism risk location (Damascus, Kabul, Tehran, etc.) |

**15 High-Risk Countries:** AF, IR, KP, SY, IQ, YE, SO, LY, SD, CU, VE, MM, BY, RU, LB

### Name Matching (`ows/rules.py`)

Name similarity uses the same algorithm as `feature_builder.py`:

```
score = 0.7 × token_cosine_similarity + 0.3 × (1 − normalised_levenshtein)
```

Threshold: **0.75** (configurable). A score ≥ 0.75 means the names are considered a match.

The engine also checks aliases — if the watchlist entry has aliases like "Abd al-Rahman" for "Abdul Rahman", those are evaluated too.

### OWS Engine (`ows/engine.py`)

The engine orchestrates the screening process:

1. **Pre-filter watchlist** — Uses SQL `ILIKE` to find watchlist entries with names containing the longest part of the customer's name. This avoids running expensive fuzzy matching against all 1500 entries.
2. **Apply ISAN/ESAN rules** — For each candidate watchlist entry, evaluate all 8 name-based rules.
3. **Deduplicate** — Same customer + watchlist + rule code = only one alert.
4. **Apply Country Risk rules** — These don't need specific watchlist pairing.
5. **Generate alerts** — Insert each match into the `alerts` table with `rule_family`, `rule_code`, `checked_fields`, and `match_score`.

### OWS Data Model (`ows/models.py`)

```python
@dataclass
class OWSMatchResult:
    customer_id: str
    watchlist_id: str
    rule_family: str            # "ISAN", "ESAN", "COUNTRY_RISK"
    rule_code: str              # "I050", "E010", "IR001", etc.
    checked_fields: list[str]   # ["Name", "Place", "DOB"] — what the rule COULD check
    match_score: float          # name similarity score (0.0–1.0)
    customer_name: str
    customer_city: str
    customer_country: str
    watchlist_name: str
    watchlist_city: str
    watchlist_country: str
    watchlist_dob: str | None
    customer_dob: str | None
```

**Note:** `checked_fields` says what the rule inspects, NOT what actually matched. This is the opaque output that mirrors real OWS.

---

## 4. Address Change Monitor — Event-Driven Processing

### How Address Changes Are Detected (`services/monitor.py`)

Phase 1 required manually calling `detect_address_change_and_alert()`. Phase 2 uses **automated polling**.

When a customer's address is updated (via `update_customer_address()` in `db/queries.py`), the query now sets:

```sql
UPDATE customers SET
    previous_address = current_address,
    previous_city = city,
    previous_country = country,
    current_address = 'new address',
    city = 'new_city',
    country = 'new_country',
    address_last_updated = NOW(),
    address_change_detected_at = NOW(),    -- NEW: timestamp of change
    address_change_processed = FALSE       -- NEW: flag for polling
WHERE customer_id = '...'
```

The monitor polls for unprocessed changes:

```sql
SELECT * FROM customers
WHERE address_change_processed = FALSE
  AND address_change_detected_at IS NOT NULL
ORDER BY address_change_detected_at ASC
LIMIT 50;
```

### Monitor Loop (`services/monitor.py` → `AddressChangeMonitor`)

```
┌─────────────────────────────────────────────┐
│  Monitor.start()                            │
│                                             │
│  while running:                             │
│    1. Poll for unprocessed address changes  │
│    2. For each change:                      │
│       a. Log the change detection           │
│       b. Run OWS screening → get matches    │
│       c. Generate alerts in DB              │
│       d. For each alert: run GEO pipeline   │
│       e. Log decision + explanation         │
│       f. Store case in historical memory    │
│       g. Mark address_change_processed=TRUE │
│    3. If no changes: sleep(poll_interval)   │
│    4. Ctrl+C → graceful shutdown            │
└─────────────────────────────────────────────┘
```

### Address Change Simulator (`services/simulator.py`)

For testing without manual SQL:

```python
class AddressChangeSimulator:
    def simulate_random_changes(n=1)        # Pick random customers, assign new addresses
    def simulate_specific_change(cust_id, city, country)  # Update a specific customer
```

The simulator prefers customers who have watchlist name matches (more interesting test cases). It picks new cities from a pool of 26 cities across high-risk and normal locations.

### Console Output Format

```
═══════════════════════════════════════════════════════
  GEO FALSE POSITIVE AGENT v2.0
  Monitoring customer address changes...
═══════════════════════════════════════════════════════

  Initializing components...
    GEO Agent      : ready (840 historical cases)
    ML Model       : loaded
    OWS Engine     : ready (11 rules)

[2026-03-10 11:26:58] Address change detected

  Customer ID : a237df11-e059-4339-bdec-9c4acfad17f7
  Name        : Abdul Rahman
  Old Address : Bangalore, IN
  New Address : Damascus, SY

[2026-03-10 11:26:58] OWS Screening

  Rules evaluated : 11
  Matches found   : 2
  Rules triggered : IR001, IR101

[2026-03-10 11:26:58] GEO Pipeline — Alert 1/2

  Customer   : Abdul Rahman (Damascus, SY)
  Watchlist  : Abdul Rahman (Colombo, LK)
  Rule       : IR001 (residency country risk)
  Distance   : 5361.7 km
  Probability: 0.0007
  Decision   : FALSE POSITIVE → SUPPRESS

  Explanation:
    - Geographic mismatch detected
    - Country mismatch (SY != LK)
    - 5362 km separation
    - 100% of similar historical cases were false positives

[2026-03-10 11:26:58] Summary

  Total alerts     : 2
  Suppressed       : 2
  Review           : 0
  Escalated        : 0
  Processing time  : 0.05s

───────────────────────────────────────────────────────
  Waiting for next address change... (poll: 5s)
───────────────────────────────────────────────────────
```

---

## 5. The 8-Node Pipeline — Unchanged

The entire GEO Agent pipeline is identical to Phase 1. Refer to `currentstatus.md` Section 4 for the full node-by-node detail.

**Quick recap:**

| Node | Module | Purpose |
|------|--------|---------|
| N-02 | `modules/normalization.py` | Clean & standardize addresses → ISO country codes |
| N-03 | `modules/geocoder.py` | City + country → lat/lon coordinates |
| N-04 | `modules/distance_calc.py` | Haversine distance between two points |
| N-05 | `modules/geo_rules.py` | 10 deterministic binary rules |
| N-06 | `modules/feature_builder.py` | Assemble 11D feature vector |
| N-07 | `modules/case_memory.py` | Dual-strategy historical similarity lookup |
| N-08 | XGBoost model | Predict P(true match) from 11D vector |
| N-09 | `modules/decision_engine.py` | Apply thresholds + generate SHAP explanations |

**The 11D Feature Vector (unchanged):**

| Index | Feature | Type | Range |
|-------|---------|------|-------|
| 0 | `distance_km` | Float | 0–20,000 |
| 1 | `distance_norm` | Float | 0.0–1.0 |
| 2 | `country_match` | Binary | 0/1 |
| 3 | `city_match` | Binary | 0/1 |
| 4 | `region_match` | Binary | 0/1 |
| 5 | `diaspora_probability` | Float | 0.0–1.0 |
| 6 | `ctrp_triggered` | Binary | 0/1 |
| 7 | `historical_fp_similarity` | Float | 0.0–1.0 |
| 8 | `address_similarity` | Float | 0.0–1.0 |
| 9 | `border_proximity` | Binary | 0/1 |
| 10 | `metro_cluster_match` | Binary | 0/1 |

---

## 6. Database Layer — Schema Changes

### New Table: `country_risk`

```sql
CREATE TABLE IF NOT EXISTS country_risk (
    country_code VARCHAR(5) PRIMARY KEY,
    risk_level VARCHAR(10) NOT NULL,        -- HIGH, MEDIUM
    risk_category VARCHAR(30) NOT NULL,     -- SANCTIONS, AML, TERRORISM
    list_source VARCHAR(50)                 -- OFAC_SDN, EU_SANCTIONS, etc.
);
```

Seeded with 15 high-risk countries (AF, IR, KP, SY, IQ, YE, SO, LY, SD, CU, VE, MM, BY, RU, LB).

### Modified Table: `customers` (new columns)

| Column | Type | Purpose |
|--------|------|---------|
| `yob` | INTEGER | Year of birth (for OWS rules I040, I020) |
| `previous_city` | TEXT | City before address change (for display) |
| `previous_country` | TEXT | Country before address change (for display) |
| `address_change_detected_at` | TIMESTAMP | When the address was changed |
| `address_change_processed` | BOOLEAN | FALSE = pending, TRUE = OWS+GEO pipeline completed |

### Modified Table: `watchlist` (new columns)

| Column | Type | Purpose |
|--------|------|---------|
| `yob` | INTEGER | Year of birth (for OWS rule matching) |
| `entity_type` | VARCHAR(20) | `'INDIVIDUAL'` or `'ENTITY'` (determines ISAN vs ESAN rules) |
| `list_source` | VARCHAR(50) | Which sanctions list (OFAC_SDN, EU_SANCTIONS, etc.) |

### Modified Table: `alerts` (new columns)

| Column | Type | Purpose |
|--------|------|---------|
| `rule_family` | VARCHAR(20) | `'ISAN'`, `'ESAN'`, or `'COUNTRY_RISK'` |
| `rule_code` | VARCHAR(20) | `'I050'`, `'I010'`, `'IR001'`, etc. |
| `match_fields` | JSONB | `{"checked_fields": ["Name", "Place", "DOB"]}` — opaque |
| `match_score` | FLOAT | Name similarity score (0.0–1.0) |

### New Indexes

```sql
CREATE INDEX idx_customers_address_change ON customers(address_change_processed, address_change_detected_at);
CREATE INDEX idx_alerts_rule_code ON alerts(rule_code);
CREATE INDEX idx_watchlist_country ON watchlist(country);
CREATE INDEX idx_watchlist_city ON watchlist(city);
```

### Data Volume (after seeding)

| Table | Records | Change from Phase 1 |
|-------|---------|---------------------|
| customers | ~5,000 | Now includes `yob`, `nationality` |
| watchlist | ~1,500 | Now includes `entity_type` (90% INDIVIDUAL, 10% ENTITY), `yob`, `list_source` |
| country_risk | 15 | **NEW** — high-risk country classifications |
| city_coordinates | ~500 | Unchanged |
| ctrp_locations | ~30 | Unchanged |
| migration_matrix | ~200 | Unchanged |
| historical_cases | ~840 | Unchanged (grows as alerts are processed) |

---

## 7. Complete End-to-End Example (Phase 2)

### Scenario: Abdul Rahman moves from Bangalore to Damascus

**Customer:** Abdul Rahman
- **ID:** `a237df11-e059-4339-bdec-9c4acfad17f7`
- **Current address:** Bangalore, IN
- **New address:** Damascus, SY

---

### Step 1: Address Update

```python
update_customer_address('a237df11-...', 'Damascus, Syria', 'Damascus', 'SY')
```

**What happens in the DB:**
```sql
UPDATE customers SET
    previous_address = 'Bangalore, India',
    previous_city = 'Bangalore',
    previous_country = 'IN',
    current_address = 'Damascus, Syria',
    city = 'Damascus',
    country = 'SY',
    address_last_updated = NOW(),
    address_change_detected_at = NOW(),
    address_change_processed = FALSE
WHERE customer_id = 'a237df11-...'
```

### Step 2: Monitor Detects Change

The polling query finds this customer:
```sql
SELECT * FROM customers
WHERE address_change_processed = FALSE
  AND address_change_detected_at IS NOT NULL
```

### Step 3: OWS Screening

**OWS Engine screens Abdul Rahman against the watchlist:**

1. **Pre-filter:** SQL `ILIKE '%Rahman%'` on watchlist → finds candidate: Abdul Rahman (Colombo, LK)
2. **Apply 8 name-based rules (I050, I040, I030, I020, I010, E030, E020, E010):**
   - ISAN rules check entity_type = INDIVIDUAL ✓
   - Name similarity: "Abdul Rahman" vs "Abdul Rahman" = 1.0 ≥ 0.75 ✓
   - Place check (city OR country): Damascus ≠ Colombo AND SY ≠ LK → **Place fails** ✗
   - **Result: No ISAN rules fire** (because Place doesn't match)
3. **Apply Country Risk rules:**
   - `IR001` (Residency): SY is in high-risk list → **FIRES** ✓
   - `IN001` (Nationality): Customer nationality = IN, not in high-risk list → ✗
   - `IR101` (CTRP City): Damascus is a CTRP location → **FIRES** ✓

**OWS Output:**
```
Rules evaluated : 11
Matches found   : 2
Rules triggered : IR001, IR101
```

**Notice:** Even though there's an exact name match (Abdul Rahman), the ISAN rules didn't fire because "Place" (city OR country) didn't match. Only country risk rules fired because Damascus/Syria is high-risk. This is realistic — in a real system, country risk rules generate alerts regardless of name matching.

### Step 4: GEO Pipeline (for each alert)

**Alert 1: IR001 (residency country risk)**

```
Customer: Abdul Rahman (Damascus, SY)
Watchlist: Abdul Rahman (Colombo, LK)

N-02 Normalise:  Damascus → {city: Damascus, country: SY}
                 Colombo  → {city: Colombo, country: LK}

N-03 Geocode:    Damascus → lat=33.5138, lon=36.2765
                 Colombo  → lat=6.9271, lon=79.8612

N-04 Distance:   Haversine = 5361.7 km → CROSS_BORDER

N-05 Rules:      country_match=0, city_match=0, region_match=0,
                 ctrp_triggered=1 (Damascus is CTRP),
                 border_proximity=0, metro_cluster=0

N-06 Features:   diaspora(SY, LK) = 0.01 (very low)
                 address_similarity("Damascus, SY", "Colombo, LK") ≈ 0.05
                 Vector: [5361.7, 1.0, 0, 0, 0, 0.01, 1, 0.5, 0.05, 0, 0]

N-07 Memory:     Top 20 neighbors: all FP (label=0)
                 hist_fp_similarity = 1.0
                 Vector[7] updated: 0.5 → 1.0

N-08 XGBoost:    Input: [5361.7, 1.0, 0, 0, 0, 0.01, 1, 1.0, 0.05, 0, 0]
                 Output: 0.0007 (0.07% chance of true match)

N-09 Decision:   0.0007 < 0.30 → GEO_MISMATCH → auto_suppress
                 Confidence: 99.93%
```

**Decision: FALSE POSITIVE → SUPPRESS**

Reasoning:
- 5362 km separation (Damascus to Colombo)
- Different countries (SY ≠ LK)
- Different regions
- No diaspora corridor
- 100% of similar historical cases were false positives

### Step 5: Post-Pipeline

- Alert status updated: `SUPPRESSED`
- Case stored in `historical_cases` (enriches future N-07 lookups)
- Customer marked: `address_change_processed = TRUE`
- Won't be re-processed on next poll

---

## 8. File Map (Phase 2)

```
geo-fp-agent/
├── main.py                          # Event monitor entry point (REWRITTEN)
│                                    #   --seed, --simulate N, --poll-interval, --no-monitor
│
├── agents/
│   └── geo_agent.py                 # N-01 Orchestrator (MODIFIED: added rule_code fields to OWSAlert)
│
├── modules/                         # ALL UNCHANGED — core pipeline
│   ├── normalization.py             # N-02 Address normalisation (3-stage)
│   ├── geocoder.py                  # N-03 Lat/lon lookup with LRU cache
│   ├── distance_calc.py             # N-04 Haversine + distance categories
│   ├── geo_rules.py                 # N-05 10 deterministic rules
│   ├── feature_builder.py           # N-06 11D feature vector assembly
│   ├── case_memory.py               # N-07 Dual-strategy historical memory
│   └── decision_engine.py           # N-09 Thresholds + SHAP + explanations
│
├── ows/                             # NEW — OWS Rules Engine package
│   ├── __init__.py
│   ├── models.py                    # OWSMatchResult dataclass
│   ├── rules.py                     # 11 rule definitions (I050, I040, I030, I020, I010,
│   │                                #   E030, E020, E010, IR001, IN001, IR101)
│   └── engine.py                    # OWSEngine: screening + alert generation
│
├── services/
│   ├── alert_service.py             # Alert lifecycle (Phase 1, still used for status updates)
│   ├── monitor.py                   # NEW — AddressChangeMonitor polling loop
│   └── simulator.py                 # NEW — AddressChangeSimulator for testing
│
├── db/
│   ├── connection.py                # PostgreSQL pool (MODIFIED: migration with savepoints)
│   ├── schema.sql                   # 8-table schema (MODIFIED: new columns + country_risk table)
│   ├── queries.py                   # All SQL queries (MODIFIED: new queries for OWS + polling)
│   └── seed_data.py                 # Data seeding (MODIFIED: entity_type, yob, country_risk)
│
├── training/
│   ├── generate_dataset.py          # Synthetic dataset generation
│   └── train_model.py               # XGBoost training pipeline
│
├── models/
│   └── xgboost_geo_model.pkl        # Trained XGBoost model (UNCHANGED)
│
├── data/                            # ALL UNCHANGED — reference data CSVs
│   ├── city_coordinates.csv
│   ├── ctrp_locations.csv
│   ├── migration_matrix.csv
│   ├── synthetic_ows_alerts.csv
│   └── historical_cases.csv
│
├── currentstatus.md                 # Phase 1 documentation
├── currentstatus1.md                # Phase 2 documentation (this file)
├── claude.md                        # Implementation strategy document
└── PHASE1.md                        # Original architecture documentation
```

### New Files Summary

| File | Lines | Purpose |
|------|-------|---------|
| `ows/__init__.py` | 1 | Package init |
| `ows/models.py` | 25 | `OWSMatchResult` dataclass with opaque `checked_fields` |
| `ows/rules.py` | 320 | 8 `RuleDefinition` entries + single `OWSRule` class + 3 Country Risk classes |
| `ows/engine.py` | 125 | `OWSEngine` — screening orchestration + alert generation |
| `services/monitor.py` | 210 | `AddressChangeMonitor` — polling loop + console output |
| `services/simulator.py` | 95 | `AddressChangeSimulator` — test address change generator |

### Modified Files Summary

| File | Change | Impact |
|------|--------|--------|
| `main.py` | Rewritten as event monitor | High — new entry point |
| `agents/geo_agent.py` | Added `rule_family`, `rule_code`, `match_score` to `OWSAlert` | Low — additive only |
| `db/schema.sql` | New columns on 3 tables + `country_risk` table + new indexes | Medium |
| `db/queries.py` | ~10 new query functions, existing queries updated for new columns | Medium |
| `db/seed_data.py` | Seeds `entity_type`, `yob`, `list_source`, `country_risk` table | Medium |
| `db/connection.py` | `init_schema()` uses savepoints for safe column migrations | Low |

---

## 9. Key Thresholds & Constants

### Unchanged from Phase 1

| Parameter | Value | Location |
|-----------|-------|----------|
| Suppress threshold | < 0.30 | `decision_engine.py` |
| Escalate threshold | > 0.60 | `decision_engine.py` |
| Review band | 0.30 – 0.60 | `decision_engine.py` |
| Memory k-neighbors | 20 | `case_memory.py` |
| Memory blend (vector:pair) | 0.6 : 0.4 | `case_memory.py` |
| Address similarity blend | 0.7 TF-IDF + 0.3 Levenshtein | `feature_builder.py` |
| Distance normalization cap | 5000 km | `distance_calc.py` |
| Border proximity threshold | < 100 km | `geo_rules.py` |
| Feature dimensions | 11 | `feature_builder.py` |
| XGBoost trees | 200 | `train_model.py` |
| XGBoost max depth | 6 | `train_model.py` |
| LRU cache size (geocoder) | 4096 | `geocoder.py` |

### New in Phase 2

| Parameter | Value | Location |
|-----------|-------|----------|
| OWS name match threshold | 0.75 | `ows/rules.py` |
| OWS DOB similarity tolerance | ±2 years | `ows/rules.py` |
| Monitor poll interval (default) | 5.0 seconds | `main.py` |
| Monitor poll batch size | 50 customers | `db/queries.py` |
| High-risk countries | 15 | `db/seed_data.py` |
| Watchlist entity ratio | 90% INDIVIDUAL / 10% ENTITY | `db/seed_data.py` |
| Watchlist entries without DOB | 10% | `db/seed_data.py` |

---

## 10. How to Run the System

### First Time Setup

```bash
python main.py --seed
```

Seeds the database with 5000 customers, 1500 watchlist, 15 country risk entries, reference data.

### Test a Single Address Change (Manual)

**Step 1:** Find a customer with watchlist matches:
```bash
python -c "
import sys; sys.path.insert(0, '.')
from db.connection import get_cursor
with get_cursor() as cur:
    cur.execute('''
        SELECT c.customer_id, c.name, c.city, c.country,
               w.name, w.city, w.country
        FROM customers c
        JOIN watchlist w ON LOWER(c.name) = LOWER(w.name)
        WHERE w.entity_type = 'INDIVIDUAL' LIMIT 5
    ''')
    for r in cur.fetchall():
        print(r[0], r[1], '@', r[2], r[3], '|', r[4], '@', r[5], r[6])
"
```

**Step 2:** Update their address:
```bash
python test_update.py    # (or inline python command)
```

**Step 3:** Process:
```bash
python -c "
import sys; sys.path.insert(0, '.')
from agents.geo_agent import GeoAgent
from ows.engine import OWSEngine
from services.monitor import AddressChangeMonitor
from db.queries import poll_address_changes
geo_agent = GeoAgent(use_db=True)
ows_engine = OWSEngine()
ows_engine.init_from_db()
monitor = AddressChangeMonitor(ows_engine=ows_engine, geo_agent=geo_agent)
for customer in poll_address_changes(limit=10):
    monitor.process_single(customer)
"
```

### Simulate Random Address Changes

```bash
python main.py --simulate 3 --no-monitor     # Process 3 random changes immediately
python main.py --simulate 5                   # Create 5 changes, then start polling
```

### Start Monitoring Loop

```bash
python main.py                                # Default 5-second poll
python main.py --poll-interval 10             # Custom interval
```

Press `Ctrl+C` for graceful shutdown.
