# GEO False Positive Agent — Current System Status

> **Last Updated:** 2026-03-09
> **Branch:** `feature/postgres-integration`
> **Status:** Fully operational (Phase 1 — PostgreSQL Integration)

---

## Table of Contents

1. [System Overview](#1-system-overview)
2. [Database Layer](#2-database-layer)
3. [Address Change Detection — How Alerts Are Born](#3-address-change-detection--how-alerts-are-born)
4. [The 8-Node Pipeline — How Screening Works](#4-the-8-node-pipeline--how-screening-works)
5. [Post-Pipeline — What Happens After a Decision](#5-post-pipeline--what-happens-after-a-decision)
6. [ML Model — XGBoost Training & Prediction](#6-ml-model--xgboost-training--prediction)
7. [Historical Memory — How the System Learns](#7-historical-memory--how-the-system-learns)
8. [Complete End-to-End Example](#8-complete-end-to-end-example)
9. [File Map](#9-file-map)
10. [Key Thresholds & Constants](#10-key-thresholds--constants)

---

## 1. System Overview

This system reduces **false positives in sanctions/watchlist screening** for a bank. When a customer's address changes, the system checks if their name matches any entry on the sanctions watchlist. If it does, instead of blindly escalating every match (which generates thousands of false positives), the system runs an **8-node ML pipeline** that analyzes the geographic relationship between the customer's new address and the watchlist entry's known location.

### The Core Question

> *"Customer Ahmed Khan lives in Mumbai. Watchlist entry Ahmed Khan is in Kabul. Are these the same person, or just two people with the same name?"*

The system answers this with a probability score (0.0 to 1.0) and an action (SUPPRESS / REVIEW / ESCALATE).

### High-Level Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                     BANK CORE SYSTEM                             │
│  Customer updates address → triggers address change event        │
└──────────────────┬───────────────────────────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────────────────────────┐
│              ALERT SERVICE (services/alert_service.py)           │
│  1. Detect address change                                        │
│  2. Search watchlist for name matches                            │
│  3. Create PENDING alert for each match                          │
└──────────────────┬───────────────────────────────────────────────┘
                   │ One alert per watchlist match
                   ▼
┌──────────────────────────────────────────────────────────────────┐
│              GEO AGENT PIPELINE (agents/geo_agent.py)            │
│  N-02 Normalise → N-03 Geocode → N-04 Distance → N-05 Rules     │
│  → N-06 Features → N-07 Memory → N-08 XGBoost → N-09 Decision   │
└──────────────────┬───────────────────────────────────────────────┘
                   │
                   ▼
┌──────────────────────────────────────────────────────────────────┐
│                     DECISION OUTPUT                              │
│  SUPPRESS (auto-close)  |  REVIEW (analyst queue)  |  ESCALATE  │
│  Alert status updated   |  Case stored in memory for learning   │
└──────────────────────────────────────────────────────────────────┘
```

---

## 2. Database Layer

### Connection (`db/connection.py`)

- **PostgreSQL** with connection pooling via `psycopg2.SimpleConnectionPool` (min=2, max=10)
- Config from environment variables: `GEO_DB_NAME`, `GEO_DB_USER`, `GEO_DB_PASSWORD`, `GEO_DB_HOST`, `GEO_DB_PORT`
- Context managers `get_connection()` and `get_cursor()` handle auto-commit/rollback
- `init_schema()` runs `schema.sql` on startup and applies migrations (e.g., adding new columns)

### 7 Tables (`db/schema.sql`)

| Table | Purpose | Key Columns |
|-------|---------|-------------|
| **customers** | Bank customer records | `customer_id`, `name`, `current_address`, `previous_address`, `city`, `country`, `address_last_updated` |
| **watchlist** | Sanctions/PEP entries | `watchlist_id`, `name`, `aliases[]`, `city`, `country`, `sanction_type`, `risk_level`, `ctrp_flag` |
| **alerts** | Generated screening alerts | `alert_id`, `customer_id`, `watchlist_id`, `status` (NEW→SUPPRESSED/REVIEW/ESCALATED), `reason` |
| **historical_cases** | Processed alerts with full feature vectors | All 11 feature columns, `city_pair_key`, `final_decision`, `analyst_label`, `risk_score` |
| **city_coordinates** | Geocoding lookup | `city`, `country`, `lat`, `lon`, `population`, `region` |
| **ctrp_locations** | Counter-terrorism risk locations | `city`, `country`, `risk_score` |
| **migration_matrix** | Diaspora probability data | `origin_country`, `destination_country`, `diaspora_probability` |

### Data Volume (after seeding via `db/seed_data.py`)

| Table | Records | Source |
|-------|---------|--------|
| customers | ~5,000 | Synthetically generated (region-based names) |
| watchlist | ~1,500 | Synthetically generated (with aliases, DOBs, CTRP flags) |
| city_coordinates | ~500 | Loaded from CSV |
| ctrp_locations | ~30 | Loaded from CSV (Damascus, Tehran, Kabul, etc.) |
| migration_matrix | ~200 | Loaded from CSV (country-pair diaspora probabilities) |
| historical_cases | ~840 | From training data CSV (70% of synthetic alerts) |

---

## 3. Address Change Detection — How Alerts Are Born

**File:** `services/alert_service.py` → `detect_address_change_and_alert()`

This is the **entry point** for the entire system. Nothing happens until a customer's address changes.

### Step-by-Step Process

```
INPUT: customer_id, new_address, new_city, new_country
```

**Step 1 — Fetch Current Customer**
```python
customer = queries.get_customer(customer_id)
# Returns: {name, current_address, previous_address, city, country, ...}
```

**Step 2 — Check If Address Actually Changed**
```python
if old_address.strip().lower() == new_address.strip().lower():
    return None  # No change → no alert → nothing happens
```
This prevents duplicate alerts if the same address is submitted twice.

**Step 3 — Update Customer Record**
```sql
UPDATE customers
SET previous_address = current_address,    -- Save old address
    current_address = 'new_address',       -- Set new address
    city = 'new_city',
    country = 'new_country',
    address_last_updated = NOW()
WHERE customer_id = '...'
```
The old address is preserved in `previous_address` for audit trail.

**Step 4 — Search Watchlist for Name Matches**
```python
watchlist_matches = queries.find_watchlist_matches(customer["name"])
```
This performs a **case-insensitive name search** across:
- The `name` column directly
- The `aliases` array (e.g., watchlist entry "Abdul Rahman" might have alias "Abd al-Rahman")

```sql
SELECT * FROM watchlist
WHERE LOWER(name) = LOWER(%s)
   OR LOWER(%s) = ANY(SELECT LOWER(unnest(aliases)))
```

**Step 5 — Create One Alert Per Match**
For each watchlist match found:
```python
alert_id = queries.create_alert(
    customer_id=customer_id,
    watchlist_id=wl["watchlist_id"],
    reason="ADDRESS_CHANGE"
)
```
```sql
INSERT INTO alerts (alert_id, customer_id, watchlist_id, status, reason, created_at)
VALUES (uuid_generate_v4(), '...', '...', 'NEW', 'ADDRESS_CHANGE', NOW())
```

**Output:**
```python
{
    "customer_id": "6411d3ea-...",
    "address_changed": True,
    "old_address": "Mazar-i-Sharif, Afghanistan",
    "new_address": "Lucknow, India",
    "alerts_created": 10,
    "alert_ids": ["b13da082-...", "2bfcd1ae-...", ...],
    "watchlist_matches": 10
}
```

### Why Raw SQL UPDATE Won't Work

A direct `UPDATE customers SET current_address = '...'` in psql will change the row, but it will **NOT**:
- Move `current_address` → `previous_address`
- Search the watchlist for name matches
- Create any alert records

Without alerts, `get_pending_alerts()` returns nothing and the pipeline never runs. You **must** use `detect_address_change_and_alert()` to trigger the full flow.

---

## 4. The 8-Node Pipeline — How Screening Works

**File:** `agents/geo_agent.py` → `GeoAgent.process_alert()`

Once alerts exist with `status = 'NEW'`, the pipeline processes each one. Every alert is a **(customer, watchlist_entry)** pair.

### Pipeline Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│ INPUT: OWSAlert                                                      │
│   customer: (name, city, country)                                    │
│   watchlist: (name, city, country)                                   │
└──────────┬──────────────────────────────────────────────────────────┘
           │
     ┌─────▼─────┐
     │  N-02      │  NORMALISE
     │            │  "Mumbai, India" → {city: Mumbai, country: IN}
     │            │  "Kabul, Afghanistan" → {city: Kabul, country: AF}
     └─────┬─────┘
           │
     ┌─────▼─────┐
     │  N-03      │  GEOCODE
     │            │  Mumbai → lat=19.076, lon=72.878
     │            │  Kabul  → lat=34.555, lon=69.208
     └─────┬─────┘
           │
     ┌─────▼─────┐
     │  N-04      │  DISTANCE (Haversine)
     │            │  1758.9 km → CROSS_BORDER
     └─────┬─────┘
           │
     ┌─────▼─────┐
     │  N-05      │  RULES (10 deterministic rules)
     │            │  country_match=0, city_match=0, ctrp=1,
     │            │  border_proximity=0, metro_cluster=0
     └─────┬─────┘
           │
     ┌─────▼─────┐
     │  N-06      │  FEATURES (build 11D vector)
     │            │  + diaspora_probability
     │            │  + address_similarity
     └─────┬─────┘
           │
     ┌─────▼─────┐
     │  N-07      │  MEMORY (historical case lookup)
     │            │  hist_fp_similarity = 1.0 (100% of similar
     │            │  historical cases were false positives)
     └─────┬─────┘
           │
     ┌─────▼─────┐
     │  N-08      │  XGBOOST PREDICTION
     │            │  Input: 11D feature vector
     │            │  Output: geo_match_probability = 0.0007
     └─────┬─────┘
           │
     ┌─────▼─────┐
     │  N-09      │  DECISION
     │            │  0.0007 < 0.30 → GEO_MISMATCH → auto_suppress
     │            │  + SHAP explanation
     └─────┬─────┘
           │
           ▼
     OUTPUT: GeoDecision
```

### Node-by-Node Detail

---

#### N-02: Address Normalisation (`modules/normalization.py`)

**Purpose:** Clean and standardize raw address strings into canonical form.

**Three-stage pipeline:**

1. **Lexical Cleaning** — lowercase, strip punctuation, expand abbreviations
   - `"St."` → `"Street"`, `"Ave."` → `"Avenue"`, etc.

2. **Country Standardisation** — resolve to ISO 3166-1 alpha-2
   - `"Afghanistan"` → `AF`, `"UAE"` → `AE`, `"United Kingdom"` → `GB`
   - Supports full names, abbreviations, ISO alpha-2, and alpha-3 codes
   - 150+ mappings including historical names (`"Persia"` → `IR`, `"Burma"` → `MM`)

3. **City Name Resolution** — historical/variant names to canonical English
   - `"Bombay"` → `"Mumbai"`, `"Constantinople"` → `"Istanbul"`, `"Peking"` → `"Beijing"`
   - 30+ city alias mappings

4. **Street Name Suppression** — detect city names used as street names
   - `"123 Damascus Street, London"` → sets `suppression_flag = True`
   - Prevents false matches where "Damascus" appears in a London street address

**Output:** `NormalisedAddress(city="Mumbai", country_iso="IN", suppression_flag=False)`

---

#### N-03: Geocoding (`modules/geocoder.py`)

**Purpose:** Convert city + country to latitude/longitude coordinates.

**How it works:**
1. On startup, loads entire `city_coordinates` table (~500 cities) into an in-memory dict
2. Lookup key: `"{city_lower}|{COUNTRY_UPPER}"` (e.g., `"mumbai|IN"`)
3. If exact match not found, falls back to city-name-only lookup (ambiguous but useful)
4. Results cached in LRU cache (4096 entries) for repeat lookups

**Output:** `GeoCoordinate(lat=19.076, lon=72.878, city="Mumbai", country="IN", population=20400000, region="South Asia")`

If geocoding fails for either location, the pipeline falls back to a heuristic decision (N-08/N-09 skipped).

---

#### N-04: Distance Calculation (`modules/distance_calc.py`)

**Purpose:** Compute how far apart the two locations are.

**Haversine Formula:**
```
R = 6371 km (Earth radius)
a = sin²(Δlat/2) + cos(lat1) × cos(lat2) × sin²(Δlon/2)
distance = 2R × arcsin(√a)
```

**Distance Categories:**
| Range | Category | Meaning |
|-------|----------|---------|
| 0–50 km | `SAME_CITY` | Very likely same location |
| 50–300 km | `SAME_REGION` | Could be commuting distance |
| 300–800 km | `SAME_COUNTRY` | Same country, different area |
| >800 km | `CROSS_BORDER` | Different regions entirely |

**Normalisation:** `distance_norm = min(distance_km / 5000, 1.0)`
- 5000 km = maximum meaningful distance for normalization
- This gives the ML model a [0,1] scaled version alongside raw km

**Output:** `DistanceResult(distance_km=1758.9, distance_norm=0.3518, category=CROSS_BORDER)`

---

#### N-05: Geo Rule Engine (`modules/geo_rules.py`)

**Purpose:** Apply 10 deterministic rules to produce binary signals (0 or 1).

These rules don't make decisions — they produce features for the ML model.

| # | Rule | Logic | Example |
|---|------|-------|---------|
| 1 | **Country Match** | `customer_country == watchlist_country` | IN vs AF → 0 |
| 2 | **City Match** | Case-insensitive city comparison | Mumbai vs Kabul → 0 |
| 3 | **Region Match** | Same macro-region (South Asia, Middle East, etc.) | South Asia vs South Asia → 1 |
| 4 | **City Hierarchy Anomaly** | Same city name, different country (e.g., Birmingham UK vs US) | Flags ambiguous matches |
| 5 | **CTRP Triggered** | Watchlist city is a counter-terrorism risk location | Kabul → 1, Dubai → 0 |
| 6 | **Address Suppression** | City name found in street field (e.g., "Damascus Street") | Prevents false city match |
| 7 | **Border Proximity** | Distance < 100 km AND different countries | Strasbourg↔Kehl (4.7 km, FR vs DE) → 1 |
| 8 | **Metro Cluster** | Cities in same metropolitan area | Dubai↔Sharjah → 1, Strasbourg↔Kehl → 1 |
| 9 | **Common City Name** | City name exists in multiple countries | "Birmingham", "Springfield" → 1 |
| 10 | **Migration Plausible** | `diaspora_probability > 0.25` | AF→PK corridor → 1 |

**Metro Clusters (hardcoded):**
```python
{Dubai, Sharjah, Abu Dhabi}     → "UAE Metro"
{San Francisco, Oakland}        → "SF Bay Area"
{London, Manchester}            → "UK Metro"
{Tokyo, Osaka}                  → "Japan Metro"
{Delhi, New Delhi}              → "Delhi NCR"
{Strasbourg, Kehl}              → "Rhine Border"
```

**Output:** `RuleSignals(country_match=0, city_match=0, ctrp_triggered=1, border_proximity=0, metro_cluster_match=0, ...)`

---

#### N-06: Feature Builder (`modules/feature_builder.py`)

**Purpose:** Assemble the final 11-dimensional feature vector for the ML model.

**Two additional computations happen here:**

**Diaspora Probability:**
- Looks up `migration_matrix` table for `(origin_country, destination_country)` pair
- Example: `(AF, PK)` → 0.20, meaning 20% probability of Afghan diaspora in Pakistan
- If no data found → default 0.01

**Address Similarity:**
- Compares the full address strings (not just city names)
- Formula: `0.7 × TF-IDF_cosine + 0.3 × (1 - normalised_levenshtein)`
- Token overlap via cosine similarity catches shared words
- Levenshtein edit distance catches near-miss spelling

**The 11D Feature Vector (in exact order):**

| Index | Feature | Type | Range | Description |
|-------|---------|------|-------|-------------|
| 0 | `distance_km` | Float | 0–20,000 | Raw Haversine distance |
| 1 | `distance_norm` | Float | 0.0–1.0 | Normalized distance (km/5000, capped at 1) |
| 2 | `country_match` | Binary | 0/1 | Same country? |
| 3 | `city_match` | Binary | 0/1 | Same city? |
| 4 | `region_match` | Binary | 0/1 | Same macro-region? |
| 5 | `diaspora_probability` | Float | 0.0–1.0 | Migration corridor probability |
| 6 | `ctrp_triggered` | Binary | 0/1 | Watchlist city is counter-terrorism location? |
| 7 | `historical_fp_similarity` | Float | 0.0–1.0 | FP ratio from historical memory (set by N-07) |
| 8 | `address_similarity` | Float | 0.0–1.0 | TF-IDF + Levenshtein address comparison |
| 9 | `border_proximity` | Binary | 0/1 | Within 100 km, different countries? |
| 10 | `metro_cluster_match` | Binary | 0/1 | Same metro area? |

**Output:** `[1758.9, 0.3518, 0.0, 0.0, 0.0, 0.2, 1.0, 0.5, 0.0667, 0.0, 0.0]`

(Note: index 7 is initially set to 0.5 default; N-07 overwrites it with actual historical data)

---

#### N-07: Historical Case Memory (`modules/case_memory.py`)

**Purpose:** Look up similar past cases to inform the current prediction. "Have we seen this kind of alert before? Was it a false positive?"

**Dual-Strategy Lookup:**

**Strategy 1 — Vector Similarity (k-NN):**
- Takes the current feature vector (without index 7, the historical field itself)
- Computes cosine similarity against all stored historical vectors
- Finds k=20 nearest neighbors
- Computes FP ratio: `count(label=0) / k`
- Example: 18 of 20 neighbors were FP → ratio = 0.90

**Strategy 2 — Exact City-Pair Lookup:**
- Constructs a key: `"mumbai|in::kabul|af"` (alphabetically sorted)
- Searches `historical_cases` WHERE `city_pair_key = key`
- Computes FP ratio among exact city-pair matches
- Example: 5 past Mumbai↔Kabul cases, all FP → ratio = 1.0

**Combination:**
```python
if both strategies have results:
    combined = 0.6 × vector_ratio + 0.4 × pair_ratio
elif only vector:
    combined = vector_ratio
else:
    combined = 0.5  # no history, neutral
```

**Temporal Isolation:** Only uses cases with `created_at < alert.timestamp` to prevent lookahead bias.

**Output:** `MemoryResult(hist_fp_similarity=1.0, strategy="vector_only", num_neighbours=20, num_pair_matches=0)`

The feature vector's index 7 is updated with this value before being passed to XGBoost.

---

#### N-08: XGBoost Prediction (`models/xgboost_geo_model.pkl`)

**Purpose:** Predict the probability that this is a true geographic match (not a false positive).

**Model Details:**
- **Algorithm:** XGBoost binary classifier (`binary:logistic`)
- **Trees:** 200 boosted decision trees
- **Max depth:** 6 levels per tree
- **Learning rate:** 0.05 (slow, stable)
- **Input:** 11D feature vector
- **Output:** Single float [0.0, 1.0] — probability of true match

**How it works internally:**
Each tree asks questions like:
```
Is country_match = 1?
  Yes → Is city_match = 1?
    Yes → Is distance < 10 km? → High probability (0.99)
    No → Is address_similarity > 0.5? → Medium probability (0.65)
  No → Is distance > 2000 km?
    Yes → Is historical_fp_similarity > 0.8? → Very low probability (0.001)
```
The 200 trees vote, and the combined probability is the output.

**Performance (current model):**
- AUC-ROC: 0.9981
- FP reduction rate: 98.7% (of all false positives, 98.7% are auto-suppressed)
- True match recall: 100% (no real matches are accidentally suppressed)

**Output:** `geo_match_probability = 0.0007`

---

#### N-09: Decision Engine (`modules/decision_engine.py`)

**Purpose:** Convert probability into an actionable decision with explanations.

**Three-Tier Threshold:**

| Probability | Signal | Action | Confidence |
|-------------|--------|--------|------------|
| < 0.30 | `GEO_MISMATCH` | `auto_suppress` | `1 - probability` |
| 0.30 – 0.60 | `UNCERTAIN` | `analyst_review` | 0.50 (fixed) |
| > 0.60 | `GEO_MATCH` | `escalate` | `probability` |

**SHAP Explanations:**
For each feature, the system computes a contribution score showing how much it pushed the prediction toward "true match" (+) or "false positive" (−):

```
country_match     -0.4416  ████████  (toward FP)     ← strongest signal
address_similarity -0.1302  ██        (toward FP)
distance_km       -0.0294             (toward FP)
ctrp_triggered    +0.0097             (toward match)  ← only positive signal
```

**Human-Readable Explanation:**
Auto-generated text for audit trail:
> "Geographic mismatch detected. Country mismatch (IN != AF). 1759 km separation. 100% of similar historical cases were false positives."

**Output:**
```python
GeoDecision(
    alert_id="GEO-2024-00847",
    geo_match_probability=0.0007,
    signal="GEO_MISMATCH",
    action="auto_suppress",
    confidence=0.999,
    feature_vector=[...],
    shap_contributions={...},
    explanation="Geographic mismatch detected..."
)
```

---

## 5. Post-Pipeline — What Happens After a Decision

After the pipeline returns a `GeoDecision`, two things happen:

### 5a. Alert Status Update (`services/alert_service.py` → `complete_alert()`)

```python
status_map = {
    "GEO_MISMATCH": "SUPPRESSED",   # Auto-closed, no analyst action needed
    "UNCERTAIN":     "REVIEW",       # Sent to analyst review queue
    "GEO_MATCH":     "ESCALATED",    # Flagged for compliance investigation
}
```

```sql
UPDATE alerts SET status = 'SUPPRESSED', updated_at = NOW()
WHERE alert_id = '...'
```

### 5b. Case Stored in Historical Memory (`services/alert_service.py` → `store_case_result()`)

The entire pipeline result is persisted for future learning:

```sql
INSERT INTO historical_cases (
    case_id, alert_id, customer_id, watchlist_id,
    customer_city, customer_country, watchlist_city, watchlist_country,
    distance_km, distance_norm, country_match, city_match, region_match,
    diaspora_probability, ctrp_triggered, historical_fp_similarity,
    address_similarity, border_proximity, metro_cluster_match,
    city_pair_key, risk_score, final_decision, analyst_label, created_at
) VALUES (...)
```

Key fields:
- **`city_pair_key`**: e.g., `"kabul|af::mumbai|in"` — enables exact city-pair lookups in N-07
- **`analyst_label`**: Initially `NULL` — can be set later by a human analyst (0=FP, 1=TP)
- **`final_decision`**: `SUPPRESSED`, `REVIEW`, or `ESCALATED`

This stored case **immediately becomes available** for future N-07 memory lookups. If a similar alert comes in later, the system can reference this case to make a better-informed decision.

### The Feedback Loop

```
Alert processed → Case stored → Next similar alert queries memory
                                → Finds this case as a neighbor
                                → Adjusts hist_fp_similarity
                                → Better prediction
```

Over time, as more cases are processed, the memory module becomes more accurate at predicting whether a new alert is a false positive.

---

## 6. ML Model — XGBoost Training & Prediction

### Training Pipeline

**File:** `training/generate_dataset.py` → `training/train_model.py`

**Step 1: Generate Synthetic Dataset**

1,200+ synthetic OWS alerts with realistic feature distributions:

| Category | Count | Examples |
|----------|-------|---------|
| **True Matches (~20%)** | ~240 | Same city/country, metro clusters, border cities, diaspora corridors |
| **False Positives (~80%)** | ~960 | Cross-continent, common names, CTRP locations, random mismatches |

True match examples:
- Same city: Dubai customer ↔ Dubai watchlist
- Border: Strasbourg ↔ Kehl (4.7 km, different countries)
- Metro: Dubai ↔ Sharjah (same urban area)
- Diaspora: London ↔ Birmingham (same-country migration)

False positive examples:
- Ahmed Khan in Mumbai ↔ Ahmed Khan in Kabul (common name, different continent)
- Mohammed Ali in Cairo ↔ Mohammed Ali in Jakarta (common name, 9000 km apart)

**Step 2: Train XGBoost**

```python
params = {
    "n_estimators": 200,
    "max_depth": 6,
    "learning_rate": 0.05,
    "subsample": 0.8,
    "colsample_bytree": 0.8,
    "scale_pos_weight": neg_count / pos_count,  # Auto-balanced
    "eval_metric": "auc",
}
```

Temporal split (70/15/15):
- Train: 840 samples
- Validation: 180 samples
- Test: 180 samples (out-of-time, no leakage)

**Step 3: Evaluate**

```
Feature Importance (Gain):
  1. country_match        0.5847   ████████████████████
  2. address_similarity   0.1279   ████
  3. distance_km          0.0842   ██
  4. city_match           0.0412   █
  5. region_match         0.0389   █
  6. metro_cluster_match  0.0356   █
  7. historical_fp_sim    0.0287   █
  8. border_proximity     0.0182
  9. ctrp_triggered       0.0156
  10. diaspora_probability 0.0134
  11. distance_norm        0.0116
```

`country_match` is the single most important feature — if the countries differ, it's overwhelmingly likely to be a false positive.

**Output:** `models/xgboost_geo_model.pkl`

---

## 7. Historical Memory — How the System Learns

### Memory Loading

On startup, the agent loads historical cases:

```python
# From DB (Phase 1)
memory.load_from_db()  # Loads ~840 labeled cases
```

Each case is stored as an 11D vector + label (0=FP, 1=TP) + city_pair_key.

### How Memory Is Queried (N-07)

For a new alert with vector `[1758.9, 0.35, 0, 0, 0, 0.2, 1.0, 0.5, 0.07, 0, 0]`:

1. **Cosine similarity** computed against all 840 stored vectors
2. **Top 20 nearest neighbors** selected
3. **FP ratio** = count where label=0 / 20
4. **City-pair lookup** for `"kabul|af::mumbai|in"` in DB
5. **Combined** using 0.6/0.4 weighting

### How Memory Grows

Every processed alert adds a new case to memory. After processing 100 alerts:
- Memory grows from 840 → 940 cases
- Future N-07 lookups have more neighbors to compare against
- City-pair coverage expands (new city combinations now have history)

### Analyst Feedback (Future)

The `analyst_label` column allows human review:
```sql
UPDATE historical_cases SET analyst_label = 0 WHERE case_id = '...'  -- Confirmed FP
UPDATE historical_cases SET analyst_label = 1 WHERE case_id = '...'  -- Confirmed TP
```

When `analyst_label` is set, the memory module uses it instead of the automated `final_decision`. This creates a supervised feedback loop where human corrections improve future predictions.

---

## 8. Complete End-to-End Example

### Scenario: Aisha Malik moves from Mazar-i-Sharif to Lucknow

**Customer:** Aisha Malik
- **ID:** `6411d3ea-b479-4606-b9f6-7132cbb9c074`
- **Current address:** Mazar-i-Sharif, Afghanistan (AF)
- **New address:** Lucknow, India (IN)

---

### Phase A: Address Change & Alert Generation

**Command executed:**
```python
detect_address_change_and_alert(
    '6411d3ea-b479-4606-b9f6-7132cbb9c074',
    'Lucknow, India', 'Lucknow', 'IN'
)
```

**What happens internally:**

1. **Fetch customer:** Gets Aisha Malik's record from `customers` table
2. **Compare addresses:** `"Mazar-i-Sharif, Afghanistan" != "Lucknow, India"` → address changed
3. **Update DB:**
   ```sql
   UPDATE customers SET
     previous_address = 'Mazar-i-Sharif, Afghanistan',
     current_address = 'Lucknow, India',
     city = 'Lucknow', country = 'IN',
     address_last_updated = NOW()
   WHERE customer_id = '6411d3ea-...'
   ```
4. **Search watchlist:** `find_watchlist_matches("Aisha Malik")` → 10 matches found
5. **Create 10 alerts:** One for each watchlist entry named "Aisha Malik"

**Result:** 10 alerts with `status = 'NEW'` in the `alerts` table, each pairing Aisha Malik (Lucknow, IN) with a different watchlist entry.

---

### Phase B: Pipeline Processing (for one alert)

Let's trace one alert: **Aisha Malik (Lucknow, IN) vs. Aisha Malik (Kandahar, AF)**

#### N-02: Normalise

```
Customer: "Lucknow, India"
  → Lexical clean: "lucknow, india"
  → Country resolve: "india" → "IN"
  → City resolve: "lucknow" → "Lucknow" (no alias needed)
  → Street suppression: No city-as-street detected
  → Output: NormalisedAddress(city="Lucknow", country_iso="IN")

Watchlist: "Kandahar, Afghanistan"
  → Country resolve: "afghanistan" → "AF"
  → City resolve: "kandahar" → "Kandahar"
  → Output: NormalisedAddress(city="Kandahar", country_iso="AF")
```

#### N-03: Geocode

```
Lucknow, IN → city_coordinates lookup → key "lucknow|IN"
  → GeoCoordinate(lat=26.8467, lon=80.9462, population=3500000, region="South Asia")

Kandahar, AF → key "kandahar|AF"
  → GeoCoordinate(lat=31.6280, lon=65.7372, population=614000, region="South Asia")
```

#### N-04: Distance

```
Haversine(26.8467, 80.9462, 31.6280, 65.7372)
  Δlat = 4.78°, Δlon = -15.21°
  → distance = 1563.2 km
  → normalized = 1563.2 / 5000 = 0.3126
  → category = CROSS_BORDER (> 800 km)
```

#### N-05: Rules

```
Rule 1 (Country Match):     IN != AF → 0
Rule 2 (City Match):        Lucknow != Kandahar → 0
Rule 3 (Region Match):      South Asia == South Asia → 1
Rule 5 (CTRP):              Kandahar IS in CTRP list → 1
Rule 7 (Border Proximity):  1563 km > 100 km → 0
Rule 8 (Metro Cluster):     Not in any cluster → 0
Rule 10 (Sanctions Prox):   1563 km > 200 km → 0

Output: RuleSignals(
    country_match=0, city_match=0, region_match=1,
    ctrp_triggered=1, border_proximity=0, metro_cluster_match=0
)
```

#### N-06: Features

```
Diaspora lookup: migration_matrix(AF, IN) → 0.01 (low diaspora)
Address similarity:
  TF-IDF cosine("Lucknow, India", "Kandahar, Afghanistan") → ~0.0 (no shared tokens)
  Levenshtein("Lucknow, India", "Kandahar, Afghanistan") → ~0.85 (very different)
  Combined: 0.7 × 0.0 + 0.3 × (1 - 0.85) = 0.045 → rounded to 0.05

Feature Vector (before N-07):
[1563.2, 0.3126, 0.0, 0.0, 1.0, 0.01, 1.0, 0.5, 0.05, 0.0, 0.0]
 dist_km  d_norm  cntry city  reg  dias  ctrp  hist  addr  bord  metr
```

#### N-07: Memory

```
Vector Similarity Search:
  Compute cosine similarity of current vector vs 840 historical vectors
  Top 20 neighbors: All 20 are FP cases (label=0)
  vector_fp_ratio = 20/20 = 1.0

City-Pair Lookup:
  key = "kandahar|af::lucknow|in"
  → No exact matches found (new city pair)
  num_pair_matches = 0

Strategy: "vector_only" (no pair matches)
Combined: hist_fp_similarity = 1.0

Updated feature vector index [7]: 0.5 → 1.0
Final vector: [1563.2, 0.3126, 0.0, 0.0, 1.0, 0.01, 1.0, 1.0, 0.05, 0.0, 0.0]
```

#### N-08: XGBoost

```
Input: [1563.2, 0.3126, 0.0, 0.0, 1.0, 0.01, 1.0, 1.0, 0.05, 0.0, 0.0]

Model evaluates 200 trees:
  - country_match=0 → strong FP signal
  - distance=1563 km → strong FP signal
  - ctrp_triggered=1 → slight match signal (Kandahar is sanctioned city)
  - region_match=1 → slight match signal (both South Asia)
  - hist_fp_similarity=1.0 → strong FP signal (all similar cases were FP)

Combined probability: 0.0007 (0.07% chance of true match)
```

#### N-09: Decision

```
Probability: 0.0007
  0.0007 < 0.30 → GEO_MISMATCH → auto_suppress

Confidence: 1 - 0.0007 = 0.9993 (99.9%)

SHAP Contributions:
  country_match          -0.4416  (strongest FP signal)
  address_similarity     -0.1352
  distance_km            -0.0572
  metro_cluster_match    -0.0422
  region_match           -0.0410
  border_proximity       -0.0182
  historical_fp_sim      -0.0130
  ctrp_triggered         +0.0097  (only match signal — Kandahar is CTRP)
  city_match             -0.0024
  distance_norm          -0.0000
  diaspora_probability   -0.0000

Explanation:
  "Geographic mismatch detected. Country mismatch (IN != AF). 1563 km
   separation. 100% of similar historical cases were false positives."
```

---

### Phase C: Post-Pipeline

**Alert status updated:**
```sql
UPDATE alerts SET status = 'SUPPRESSED' WHERE alert_id = '...'
```

**Case stored in historical memory:**
```sql
INSERT INTO historical_cases (
    customer_city, customer_country, watchlist_city, watchlist_country,
    distance_km, distance_norm, country_match, city_match, region_match,
    diaspora_probability, ctrp_triggered, historical_fp_similarity,
    address_similarity, border_proximity, metro_cluster_match,
    city_pair_key, risk_score, final_decision
) VALUES (
    'Lucknow', 'IN', 'Kandahar', 'AF',
    1563.2, 0.3126, 0, 0, 1,
    0.01, 1, 1.0,
    0.05, 0, 0,
    'kandahar|af::lucknow|in', 0.0007, 'SUPPRESSED'
)
```

**Impact on future alerts:**
- If another customer moves to Lucknow and matches a Kandahar watchlist entry, N-07 will now find this case via `city_pair_key = "kandahar|af::lucknow|in"` and the vector similarity search
- The system "knows" that Lucknow↔Kandahar alerts are false positives

---

### Summary for Aisha Malik

All 10 of her alerts would follow the same pattern:
- Lucknow (IN) vs. various watchlist cities (Kabul AF, Kandahar AF, Mumbai IN, Delhi IN, etc.)
- Cross-border alerts: All SUPPRESSED (different countries, large distances)
- Same-country alerts (if any Mumbai/Delhi watchlist entries): Depends on distance and features
- All 10 cases stored in memory, enriching future predictions

---

## 9. File Map

```
geo-fp-agent/
├── main.py                          # Entry point, demo orchestrator
├── agents/
│   └── geo_agent.py                 # N-01 Orchestrator + OWSAlert + PipelineContext
├── modules/
│   ├── normalization.py             # N-02 Address normalisation (3-stage)
│   ├── geocoder.py                  # N-03 Lat/lon lookup with LRU cache
│   ├── distance_calc.py             # N-04 Haversine + distance categories
│   ├── geo_rules.py                 # N-05 10 deterministic rules
│   ├── feature_builder.py           # N-06 11D feature vector assembly
│   ├── case_memory.py               # N-07 Dual-strategy historical memory
│   └── decision_engine.py           # N-09 Thresholds + SHAP + explanations
├── services/
│   └── alert_service.py             # Alert lifecycle (create → process → close)
├── db/
│   ├── connection.py                # PostgreSQL connection pool
│   ├── schema.sql                   # 7-table schema definition
│   ├── queries.py                   # All parameterized SQL queries
│   └── seed_data.py                 # Data population (5000 customers, 1500 watchlist)
├── training/
│   ├── generate_dataset.py          # Synthetic dataset generation (1200+ alerts)
│   └── train_model.py               # XGBoost training + evaluation
├── models/
│   └── xgboost_geo_model.pkl        # Trained XGBoost model (200 trees)
├── data/
│   ├── city_coordinates.csv         # ~500 cities with lat/lon/population
│   ├── ctrp_locations.csv           # Counter-terrorism risk locations
│   ├── migration_matrix.csv         # Diaspora probability data
│   ├── synthetic_ows_alerts.csv     # Full training dataset
│   └── historical_cases.csv         # 70% of dataset for memory seeding
└── venv/                            # Python virtual environment
```

---

## 10. Key Thresholds & Constants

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
| Sanctions proximity threshold | < 200 km | `geo_rules.py` |
| Mega city population threshold | 10,000,000 | `geo_rules.py` |
| Migration plausible threshold | > 0.25 | `geo_rules.py` |
| XGBoost trees | 200 | `train_model.py` |
| XGBoost max depth | 6 | `train_model.py` |
| XGBoost learning rate | 0.05 | `train_model.py` |
| Connection pool (min/max) | 2 / 10 | `connection.py` |
| LRU cache size (geocoder) | 4096 | `geocoder.py` |
| Feature dimensions | 11 | `feature_builder.py` |
