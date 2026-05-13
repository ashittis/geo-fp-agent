# GEO False Positive Agent — End-to-End Flow

## Example: Ahmed Khan — Address Change (Herat, AF → Lucknow, IN)

```
Customer ID : 20afe061-0913-4a13-bc62-01117b9e24f7
Name        : Ahmed Khan
Old Address : Herat, AF
New Address : Lucknow, IN
```

---

## System Architecture (High-Level)

```
┌──────────────┐     ┌──────────────┐     ┌──────────────────────┐     ┌──────────────┐
│  1. TRIGGER  │────▶│  2. DETECT   │────▶│  3. OWS SCREENING    │────▶│  4. ALERTS   │
│  psql / app  │     │  Monitor     │     │  Rules Engine         │     │  Generated   │
└──────────────┘     └──────────────┘     └──────────────────────┘     └──────┬───────┘
                                                                              │
                     ┌──────────────┐     ┌──────────────────────┐            │
                     │  6. STORE    │◀────│  5. GEO PIPELINE     │◀───────────┘
                     │  Decision    │     │  N-02 → N-09         │
                     └──────────────┘     └──────────────────────┘
```

---

## Stage 1: Trigger — Address Change

An address change is recorded in the `customers` table. This can happen via:

- **psql command** (manual simulation)
- **Application code** (`db/queries.py → update_customer_address()`)
- **Simulator** (`services/simulator.py → simulate_specific_change()`)

### psql Command for Ahmed Khan

```sql
psql -U postgres -d geo_screening_system -c "
UPDATE customers SET
  previous_address = current_address,
  previous_city = city,
  previous_country = country,
  current_address = 'Lucknow, IN',
  city = 'Lucknow',
  country = 'IN',
  address_last_updated = NOW(),
  address_change_detected_at = NOW(),
  address_change_processed = FALSE
WHERE customer_id = '20afe061-0913-4a13-bc62-01117b9e24f7';
"
```

### What this UPDATE does

| Column | Before | After |
|--------|--------|-------|
| `current_address` | `Herat, AF` | `Lucknow, IN` |
| `city` | `Herat` | `Lucknow` |
| `country` | `AF` | `IN` |
| `previous_address` | *(whatever was current)* | `Herat, AF` |
| `previous_city` | *(whatever was current)* | `Herat` |
| `previous_country` | *(whatever was current)* | `AF` |
| `address_change_detected_at` | `NULL` | `NOW()` |
| `address_change_processed` | `TRUE` / `NULL` | `FALSE` |

The two critical flags are:
- **`address_change_detected_at = NOW()`** — timestamps when the change happened
- **`address_change_processed = FALSE`** — signals the monitor to pick it up

---

## Stage 2: Detection — Address Change Monitor

**File:** `services/monitor.py` → `AddressChangeMonitor`

The monitor runs a continuous polling loop (default: every 5 seconds).

### Polling Query

```sql
SELECT * FROM customers
WHERE address_change_processed = FALSE
  AND address_change_detected_at IS NOT NULL
ORDER BY address_change_detected_at ASC
LIMIT 50;
```

This query uses the index `idx_customers_address_change` on `(address_change_processed, address_change_detected_at)` for performance.

### What happens when Ahmed Khan is detected

```
[2026-03-16 14:22:01] Address change detected

  Customer ID : 20afe061-0913-4a13-bc62-01117b9e24f7
  Name        : Ahmed Khan
  Old Address : Herat, AF
  New Address : Lucknow, IN
```

The monitor then passes the customer record to the OWS Engine.

---

## Stage 3: OWS Screening — Rules Engine

**Files:** `ows/engine.py` → `OWSEngine`, `ows/rules.py` → Rule definitions

The OWS (Oracle Watchlist Screening) engine simulates real-world sanctions screening.

### Step 3a: Pre-filter Watchlist

Before expensive fuzzy matching, the engine narrows candidates:

```sql
SELECT * FROM watchlist
WHERE name ILIKE '%Khan%' OR name ILIKE '%Ahmed%';
```

This returns watchlist entries with similar names — reducing the search space from 1500+ entries to a manageable set.

### Step 3b: Apply Rules

Each candidate watchlist entry is evaluated against **11 rules** across 3 families:

#### ISAN Rules (Individual Sanctions) — 5 rules

| Code | Logic | Ahmed Khan Example |
|------|-------|-------------------|
| **I050** | Name + Place + DOB exact | Name fuzzy match with watchlist "Ahmad Khan" + city/country match + DOB must match exactly |
| **I040** | Name + Place + YOB | Same as above but only year of birth needs to match |
| **I030** | Name + Place + DOB similar (±2 years) | DOB within 2 years tolerance |
| **I020** | Name + Place + YOB + DOB conflict | Year matches but full DOB differs |
| **I010** | Name + Place only | Weakest — just name + geographic overlap |

#### ESAN Rules (Entity Sanctions) — 3 rules

| Code | Logic | Ahmed Khan Example |
|------|-------|-------------------|
| **E030** | Entity name + City + Country | N/A (Ahmed Khan is INDIVIDUAL, not ENTITY) |
| **E020** | Entity name + City | N/A |
| **E010** | Entity name + Country | N/A |

#### Country Risk Rules — 3 rules

| Code | Logic | Ahmed Khan Example |
|------|-------|-------------------|
| **IR001** | Customer country in high-risk list | `IN` checked against country_risk table |
| **IN001** | Customer nationality in high-risk list | Ahmed Khan's nationality checked |
| **IR101** | Customer city in CTRP locations | `Lucknow` checked against CTRP cities |

### Name Matching

The engine uses fuzzy string matching with a configurable threshold (default: **0.75**):

- **TF-IDF cosine similarity** (weight: 0.7) — captures structural similarity
- **Levenshtein ratio** (weight: 0.3) — captures character-level edits
- Aliases are also checked (e.g., watchlist entry "Ahmad Khan" has alias "Ahmed Khan")

### Example: Matches Found for Ahmed Khan

Suppose the watchlist contains entries like:

| Watchlist ID | Name | City | Country |
|-------------|------|------|---------|
| `a1b2...` | Ahmad Khan | Kabul | AF |
| `c3d4...` | Ahmed Ali Khan | Peshawar | PK |
| `e5f6...` | Khan Ahmed | Tehran | IR |

**Rules that fire:**

1. **I010** — "Ahmed Khan" ↔ "Ahmad Khan" (name similarity: 0.91) + Country match (AF, from previous address context)
2. **I010** — "Ahmed Khan" ↔ "Ahmed Ali Khan" (name similarity: 0.78) + Country match (IN/PK region)
3. **IR001** — If `AF` is in the high-risk country list (Afghanistan is sanctioned)

```
[2026-03-16 14:22:01] OWS Screening

  Rules evaluated : 11
  Matches found   : 3
  Rules triggered : I010, IR001
```

### OWSMatchResult Output

Each match produces an `OWSMatchResult` (defined in `ows/models.py`):

```python
OWSMatchResult(
    customer_id   = "20afe061-...",
    watchlist_id  = "a1b2...",
    rule_family   = "ISAN",
    rule_code     = "I010",
    checked_fields = ["Name", "Place"],
    match_score   = 0.91,
    customer_name = "Ahmed Khan",
    customer_city = "Lucknow",
    customer_country = "IN",
    watchlist_name = "Ahmad Khan",
    watchlist_city = "Kabul",
    watchlist_country = "AF",
)
```

---

## Stage 4: Alert Generation

**File:** `ows/engine.py` → `OWSEngine.generate_alerts()`

Each `OWSMatchResult` is inserted into the `alerts` table:

```sql
INSERT INTO alerts (
    customer_id, watchlist_id, alert_reason,
    rule_family, rule_code, match_fields, match_score,
    status
) VALUES (
    '20afe061-...', 'a1b2-...',
    'OWS Match: I010 — Name + Place',
    'ISAN', 'I010',
    '{"checked_fields": ["Name", "Place"]}',
    0.91,
    'NEW'
);
```

Each alert gets a UUID (`alert_id`) returned for tracking through the GEO pipeline.

---

## Stage 5: GEO Intelligence Pipeline

**File:** `agents/geo_agent.py` → `GeoAgent.process_alert()`

Each alert is converted to an `OWSAlert` dataclass and processed through the **8-node pipeline**:

```
N-02 → N-03 → N-04 → N-05 → N-06 → N-07 → N-08 → N-09
```

### For Ahmed Khan Alert 1 (vs. Ahmad Khan, Kabul, AF):

#### N-02: Normalisation (`modules/normalization.py`)

Standardises city and country names using 150+ country mappings.

```
Customer : Lucknow, IN  →  Lucknow, IN  (already standard)
Watchlist: Kabul, AF     →  Kabul, AF    (already standard)
```

#### N-03: Geocoding (`modules/geocoder.py`)

Looks up lat/lon coordinates from the city database (~500 cities, LRU cached).

```
Lucknow, IN  →  (26.8467, 80.9462)
Kabul, AF    →  (34.5281, 69.1723)
```

#### N-04: Distance Calculation (`modules/distance_calc.py`)

Computes Haversine (great-circle) distance between the two points.

```
Distance: Lucknow ↔ Kabul = ~1,456 km
Normalised: 1456 / 5000 = 0.291  (capped at 5000 km)
```

#### N-05: Geo Rules Engine (`modules/geo_rules.py`)

Evaluates 10 binary geographic rules:

| Rule | Check | Result | Reason |
|------|-------|--------|--------|
| Country match | IN == AF? | 0 | Different countries |
| City match | Lucknow == Kabul? | 0 | Different cities |
| Region match | South Asia == South Asia? | 1 | Same broad region |
| Diaspora plausible | AF→IN migration probability | 1 | Known AF→IN corridor (probability ~0.35) |
| CTRP triggered | Lucknow in CTRP list? | 0 | Lucknow is not a CTRP city |
| Border proximity | Distance < 100 km? | 0 | 1,456 km apart |
| Metro cluster | Both in mega-cities? | 0 | Lucknow pop < 10M threshold |

#### N-06: Feature Builder (`modules/feature_builder.py`)

Constructs the **11-dimensional feature vector**:

```python
feature_vector = [
    1456.0,    # distance_km
    0.291,     # distance_norm (distance / 5000)
    0,         # country_match (IN ≠ AF)
    0,         # city_match (Lucknow ≠ Kabul)
    1,         # region_match (both South Asia)
    0.35,      # diaspora_probability (AF→IN corridor)
    0,         # ctrp_triggered (Lucknow not CTRP)
    0.0,       # historical_fp_similarity (from N-07)
    0.12,      # address_similarity (TF-IDF + Levenshtein)
    0,         # border_proximity
    0,         # metro_cluster_match
]
```

#### N-07: Case Memory (`modules/case_memory.py`)

Queries historical cases for similar city pairs using **dual-strategy k-NN**:

- **Strategy 1 — Vector similarity** (weight: 0.6): Finds k=20 nearest neighbors by feature vector distance
- **Strategy 2 — City pair lookup** (weight: 0.4): Finds past cases with same `city_pair_key` = `"AF:Kabul|IN:Lucknow"`

```
Combined historical similarity: 0.85
(Most similar past cases were false positives)
```

The `historical_fp_similarity` in the feature vector is updated to `0.85`.

#### N-08: XGBoost Prediction (`models/xgboost_geo_model.pkl`)

The trained XGBoost model predicts the **geo-match probability** — the likelihood this is a TRUE geographic match (i.e., NOT a false positive).

```
Input:  [1456.0, 0.291, 0, 0, 1, 0.35, 0, 0.85, 0.12, 0, 0]
Output: geo_match_probability = 0.0234
```

A low probability (0.0234) means the model is **97.7% confident** this is a false positive.

#### N-09: Decision Engine (`modules/decision_engine.py`)

Applies the 3-tier threshold system:

```
Probability: 0.0234

Thresholds:
  < 0.30  →  SUPPRESS (GEO_MISMATCH)    ← Ahmed Khan falls here
  0.30–0.60 → REVIEW  (UNCERTAIN)
  > 0.60  →  ESCALATE (GEO_MATCH)

Decision: GEO_MISMATCH → SUPPRESS
```

### Console Output for This Alert

```
[2026-03-16 14:22:01] GEO Pipeline — Alert 1/3

  Customer   : Ahmed Khan (Lucknow, IN)
  Watchlist  : Ahmad Khan (Kabul, AF)
  Rule       : I010 (Name + Place)
  Distance   : 1456.2 km
  Probability: 0.0234
  Decision   : FALSE POSITIVE → SUPPRESS

  Explanation:
    - Large geographic distance (1456 km)
    - Known AF→IN migration corridor (diaspora=0.35)
    - Similar past cases were false positives (hist_sim=0.85)
    - No CTRP involvement
```

---

## Stage 6: Decision Storage

After the GEO pipeline processes each alert, results are stored in two places:

### 6a: Alert Status Update

```sql
UPDATE alerts
SET status = 'SUPPRESSED'
WHERE alert_id = '<alert_uuid>';
```

An audit log entry is also created:

```sql
INSERT INTO alert_audit_log (alert_id, old_status, new_status, actor, reason)
VALUES ('<alert_uuid>', 'NEW', 'SUPPRESSED', 'SYSTEM', 'GEO_MISMATCH (p=0.0234)');
```

### 6b: Historical Case Storage

The full feature vector and decision are stored for future N-07 lookups:

```sql
INSERT INTO historical_cases (
    alert_id, customer_id, watchlist_id,
    customer_city, customer_country,
    watchlist_city, watchlist_country,
    distance_km, distance_norm,
    country_match, city_match, region_match,
    diaspora_probability, ctrp_triggered,
    historical_fp_similarity, address_similarity,
    border_proximity, metro_cluster_match,
    city_pair_key, risk_score, final_decision
) VALUES (
    '<alert_uuid>', '20afe061-...', 'a1b2-...',
    'Lucknow', 'IN', 'Kabul', 'AF',
    1456.0, 0.291,
    0, 0, 1,
    0.35, 0,
    0.85, 0.12,
    0, 0,
    'AF:Kabul|IN:Lucknow', 0.0234, 'GEO_MISMATCH'
);
```

This case now benefits **future** screenings — when another AF→IN case appears, N-07 will find this case and factor it into the similarity score.

### 6c: Mark Address Change as Processed

```sql
UPDATE customers
SET address_change_processed = TRUE
WHERE customer_id = '20afe061-0913-4a13-bc62-01117b9e24f7';
```

This prevents the monitor from re-processing this change.

---

## Stage 7: Summary Output

After all alerts for Ahmed Khan are processed:

```
[2026-03-16 14:22:03] Summary

  Total alerts   : 3
  Suppressed     : 2
  Review         : 1
  Escalated      : 0
  Processing time: 1.42s

───────────────────────────────────────────────────────
  Waiting for next address change... (poll: 5s)
───────────────────────────────────────────────────────
```

---

## Database Tables Involved

| Table | Role in Flow | Key Columns |
|-------|-------------|-------------|
| **customers** | Source of address changes | `customer_id`, `city`, `country`, `previous_city`, `previous_country`, `address_change_processed` |
| **watchlist** | Screened against customer | `watchlist_id`, `name`, `aliases`, `city`, `country`, `dob`, `entity_type` |
| **country_risk** | Country risk rule lookup | `country_code`, `risk_level`, `risk_category` |
| **ctrp_locations** | CTRP city check (N-05, IR101) | `city`, `country`, `risk_score` |
| **alerts** | Generated alerts with OWS metadata | `alert_id`, `rule_code`, `rule_family`, `match_score`, `status` |
| **historical_cases** | Stores decisions for N-07 memory | `city_pair_key`, `risk_score`, `final_decision`, full 11D feature vector |
| **alert_audit_log** | Tracks status transitions | `alert_id`, `old_status`, `new_status` |
| **city_coordinates** | Geocoding lookup (N-03) | `city`, `country`, `lat`, `lon` |
| **migration_matrix** | Diaspora probabilities (N-05) | `origin_country`, `destination_country`, `diaspora_probability` |

---

## Running the Full Flow

### Option 1: Manual psql + Monitor

```bash
# Terminal 1 — Start the monitor
python main.py

# Terminal 2 — Trigger the address change
psql -U postgres -d geo_screening_system -c "
UPDATE customers SET
  previous_address = current_address,
  previous_city = city,
  previous_country = country,
  current_address = 'Lucknow, IN',
  city = 'Lucknow',
  country = 'IN',
  address_last_updated = NOW(),
  address_change_detected_at = NOW(),
  address_change_processed = FALSE
WHERE customer_id = '20afe061-0913-4a13-bc62-01117b9e24f7';
"
```

The monitor will detect the change within 5 seconds and process it automatically.

### Option 2: Using the Simulator

```bash
# Simulate 3 random address changes and process immediately
python main.py --simulate 3 --no-monitor

# Simulate and enter monitoring mode
python main.py --simulate 3
```

### Option 3: Specific Customer via Python

```python
from services.simulator import AddressChangeSimulator

sim = AddressChangeSimulator()
sim.simulate_specific_change(
    customer_id="20afe061-0913-4a13-bc62-01117b9e24f7",
    city="Lucknow",
    country="IN"
)
```

---

## Complete Console Output Example

```
═══════════════════════════════════════════════════════
  GEO FALSE POSITIVE AGENT v2.0
  Monitoring customer address changes...
═══════════════════════════════════════════════════════

[2026-03-16 14:22:01] Address change detected

  Customer ID : 20afe061-0913-4a13-bc62-01117b9e24f7
  Name        : Ahmed Khan
  Old Address : Herat, AF
  New Address : Lucknow, IN

[2026-03-16 14:22:01] OWS Screening

  Rules evaluated : 11
  Matches found   : 3
  Rules triggered : I010, IR001

[2026-03-16 14:22:01] GEO Pipeline — Alert 1/3

  Customer   : Ahmed Khan (Lucknow, IN)
  Watchlist  : Ahmad Khan (Kabul, AF)
  Rule       : I010 (Name + Place)
  Distance   : 1456.2 km
  Probability: 0.0234
  Decision   : FALSE POSITIVE → SUPPRESS

  Explanation:
    - Large geographic distance (1456 km)
    - Known AF→IN migration corridor (diaspora=0.35)
    - Similar past cases were false positives (hist_sim=0.85)
    - No CTRP involvement

[2026-03-16 14:22:02] GEO Pipeline — Alert 2/3

  Customer   : Ahmed Khan (Lucknow, IN)
  Watchlist  : Ahmed Ali Khan (Peshawar, PK)
  Rule       : I010 (Name + Place)
  Distance   : 1203.7 km
  Probability: 0.0891
  Decision   : FALSE POSITIVE → SUPPRESS

  Explanation:
    - Moderate geographic distance (1204 km)
    - Same South Asian region
    - Common name pattern "Khan" drives false matches

[2026-03-16 14:22:02] GEO Pipeline — Alert 3/3

  Customer   : Ahmed Khan (Lucknow, IN)
  Watchlist  : — (Country Risk)
  Rule       : IR001 (Country residency risk)
  Distance   : N/A
  Probability: 0.3200
  Decision   : UNCERTAIN → REVIEW

  Explanation:
    - Previous residency in high-risk country (AF)
    - Requires analyst review for country risk assessment

[2026-03-16 14:22:03] Summary

  Total alerts   : 3
  Suppressed     : 2
  Review         : 1
  Escalated      : 0
  Processing time: 1.42s

───────────────────────────────────────────────────────
  Waiting for next address change... (poll: 5s)
───────────────────────────────────────────────────────
```

---

## Key Design Points

1. **Opaque OWS Output** — Rules report which fields they *inspect* (`checked_fields`), not which field caused the match. This mirrors real OWS behavior.

2. **Historical Memory Loop** — Each decision is stored and feeds back into future N-07 similarity lookups. The system gets smarter over time.

3. **Feature Vector Invariance** — The 11D feature vector, XGBoost model, and decision thresholds are never modified. Only the input data changes.

4. **Pre-filtering** — Watchlist screening uses SQL `ILIKE` to narrow candidates before expensive fuzzy matching, keeping the system performant on 1500+ watchlist entries.

5. **Atomic Detection** — Address changes atomically set `address_change_processed = FALSE` and `address_change_detected_at = NOW()`, ensuring no changes are missed by the polling loop.
