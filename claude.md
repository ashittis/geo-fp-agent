# GEO False Positive Agent — System Documentation

## Architecture Overview

The system detects when a bank customer changes their address, screens the new address
against a sanctions watchlist (simulated OWS), and uses a geo-intelligence pipeline
to determine whether each alert is a false positive or a true positive.

```
Address Change (in DB)
        ↓
AddressChangeMonitor (services/monitor.py) — polls every 5s
        ↓
OWS Engine (ows/engine.py) — screens customer against watchlist
        ↓ produces OWSMatchResult(s)
GeoAgent Pipeline (agents/geo_agent.py)
  N-02 → N-03 → N-04 → N-05 → N-06 → N-07 → N-08 → N-09
        ↓ produces GeoDecision
Alert Storage (services/alert_service.py)
  → SUPPRESSED / REVIEW / ESCALATED
```

---

## Pipeline Nodes

| Node | File | What it does |
|------|------|-------------|
| N-02 | `modules/normalization.py` | Resolves obfuscated city/country to canonical forms. Calls `normalize_text()` on city before alias lookup. |
| N-03 | `modules/geocoder.py` | Converts city+country to lat/lon from PostgreSQL + CSV. LRU-cached. |
| N-04 | `modules/distance_calc.py` | Haversine distance between customer and watchlist coordinates. |
| N-05 | `modules/geo_rules.py` | 10 deterministic binary rules (country_match, city_match, CTRP, border, metro cluster, etc.). |
| N-06 | `modules/feature_builder.py` | Assembles 13D feature vector. Full address similarity includes street+district+postal. Separate street_similarity and postal_match features. |
| N-07 | `modules/case_memory.py` | k-NN lookup in historical cases; dual-strategy (vector cosine + city-pair exact match). |
| N-08 | XGBoost model | Predicts geo_match_probability (0.0–1.0). Model: `models/xgboost_geo_model.pkl`. |
| N-09 | `modules/decision_engine.py` | Three-tier threshold: <0.30 suppress, 0.30–0.60 review, >0.60 escalate. SHAP explanations. |

---

## Feature Vector (13 dimensions)

| Index | Feature | Description |
|-------|---------|-------------|
| 0 | `distance_km` | Raw Haversine distance |
| 1 | `distance_norm` | Normalised (÷5000, capped 1.0) |
| 2 | `country_match` | Binary: same ISO country |
| 3 | `city_match` | Binary: same canonical city |
| 4 | `region_match` | Binary: same geographic region |
| 5 | `diaspora_probability` | P(watchlist_origin → customer_country) from migration matrix |
| 6 | `ctrp_triggered` | Binary: CTRP location involved |
| 7 | `historical_fp_similarity` | k-NN FP ratio from case memory |
| 8 | `address_similarity` | Full address fuzzy score (street+district+city+country+postal, pre-normalised) |
| 9 | `border_proximity` | Binary: countries share a border |
| 10 | `metro_cluster_match` | Binary: same metro cluster |
| 11 | `street_similarity` | Fuzzy score of street+building strings only (0.0 if either is missing) |
| 12 | `postal_match` | 1.0 if normalised postal codes match exactly, else 0.0 |

---

## String Normalisation Pipeline (`normalize_text()`)

Applied to **all strings** before OWS matching and before computing address similarity.
Located in `utils/string_similarity.py`.

| Step | What it does | Example |
|------|-------------|---------|
| 1 | NFKC unicode normalisation | fi ligature → fi |
| 2 | Strip zero-width / BOM chars | invisible chars removed |
| 3 | German umlaut expansion | ü→ue, ö→oe, ä→ae |
| 4 | NFD + strip diacritics | é→e, ñ→n, ç→c |
| 5 | Lowercase | KABUL → kabul |
| 6 | Strip edges | leading/trailing whitespace |
| 7 | **Inter-character space collapse** | "s a l e m" → "salem", "I  R" → "IR" |
| 8 | Whitespace collapse | multiple spaces → single |
| 9 | Apostrophe fusion | O'Connor → oconnor |
| 10 | Mc/Mac prefix normalisation | McDonald → mac donald |
| 11 | Street abbreviation expansion | st→street, ave→avenue, rd→road |
| 12 | Geographic noise stopword removal | city, of, greater, district… |
| 13 | Canonical name table | Muhammad/Mohammed/Mohammad → muhammad |
| 14a | Ordinal expansion | 1st→first, 2nd→second |
| 14b | **Cardinal expansion** | 11→eleven, 3→three (house numbers) |

Key effects:
- `"S t r a s b o u r g"` → `"Strasbourg"` → geocoder finds it
- `"I  R"` → `"ir"` → `.upper()` → `"IR"` → matches high-risk country list
- `"K a b u l"` → `"kabul"` → matches CTRP table
- `"11 Ram St"` → `"eleven ram street"` == `"Eleven Ram Street"` normalised
- `"4 0 0 0 0 1"` → `"400001"` == `"400001"` → postal_match = 1.0

---

## OWS Rules Engine

**8 ISAN rules** (I050, I040, I030, I020, I010) — Individual sanctions: name fuzzy match + place + optional DOB/YOB.
**3 ESAN rules** (E030, E020, E010) — Entity sanctions: entity name + city/country.
**3 Country Risk rules** (IR001=residency, IN001=nationality, IR101=CTRP city).

All rules use `normalize_text()` before comparison. Country risk rules use `_norm()` so
obfuscated inputs like `"I  R"` or `"K a b u l"` are correctly detected.

Name matching threshold: 0.75 (configurable via `config.NAME_MATCH_THRESHOLD`).

---

## Address Similarity Computation

`compute_address_similarity(s1, s2)` in `modules/feature_builder.py` blends:
- TF-IDF cosine similarity on normalised tokens
- Normalised Levenshtein distance

**Critical:** inputs must be **pre-normalised via `normalize_text()`** before passing in,
because the function itself only calls raw `.lower()`. Pre-normalisation is done in
`agents/geo_agent.py` via `_build_addr()` and `_build_street_str()` helpers.

For **feature 8 (address_similarity)**: full address = `street + building + district + city + country + postal`.
For **feature 11 (street_similarity)**: only `street + building`.
For **feature 12 (postal_match)**: exact binary match after `normalize_text()` + strip spaces + uppercase.

---

## Decision Thresholds

| Range | Signal | Action |
|-------|--------|--------|
| < 0.30 | GEO_MISMATCH | auto_suppress |
| 0.30 – 0.60 | UNCERTAIN | analyst_review |
| > 0.60 | GEO_MATCH | escalate |

Configurable via `config.SUPPRESS_THRESHOLD` and `config.ESCALATE_THRESHOLD`.

---

## Model Performance (13D, retrained 2026-03-18)

- **Test AUC-ROC**: 0.9997
- **FP Reduction Rate**: 98.5% (false positives auto-suppressed)
- **True Match Recall**: 100.0% (no true positives missed)
- **Top feature gains**: country_match (0.596), distance_norm (0.155), address_similarity (0.063), street_similarity (0.031), postal_match (0.003)

---

## Running the System

```bash
python main.py --seed                     # Seed database (run once)
python main.py --simulate 5               # Simulate 5 address changes + monitor
python main.py --simulate 5 --no-monitor  # Process immediately, no polling
python main.py --review                   # List pending review cases
python main.py --label CASE_ID 0          # Label as FP (0) or TP (1)
python main.py --stats                    # Show suppression stats
```

---

## Training the Model

```bash
python training/generate_dataset.py   # Generates 13D synthetic dataset (~1520 records)
python training/train_model.py        # Trains XGBoost, saves to models/
```

Dataset includes:
- City/country level FPs and TPs (~1200 base records)
- Obfuscated city scenarios (inter-char, diacritics, historical aliases, phonetic names)
- **Street-level true matches**: "11 Ram St" vs "Eleven Ram Street" (cardinal expansion)
- **Street-level FPs**: same city, different street + different postal → confirms mismatch

---

## Files That Must NOT Change

- `modules/geocoder.py`
- `modules/distance_calc.py`
- `modules/geo_rules.py`

---

## Key Configuration (`config.py`)

| Parameter | Default | Description |
|-----------|---------|-------------|
| `SUPPRESS_THRESHOLD` | 0.30 | Below → auto-suppress |
| `ESCALATE_THRESHOLD` | 0.60 | Above → escalate |
| `NAME_MATCH_THRESHOLD` | 0.75 | OWS fuzzy name match cutoff |
| `K_NEIGHBORS` | 20 | k-NN neighbours for case memory |
| `MEMORY_VECTOR_WEIGHT` | 0.6 | Weight for cosine similarity in dual-strategy |
| `MEMORY_PAIR_WEIGHT` | 0.4 | Weight for city-pair exact match |

---

## What Changed vs Original (11D → 13D)

### Bugs Fixed

| Bug | Symptom | Fix |
|-----|---------|-----|
| `_resolve_city()` no normalization | "S t r a s b o u r g" → geocoder fails | Now calls `normalize_text()` first |
| WebSocket event sends raw city | Frontend N-02 shows obfuscated city | Now uses `ctx.customer_norm.city` |
| IR001/IN001/IR101 raw string compare | "I  R", "K a b u l" bypass sanctions | Now uses `_norm()` before compare |
| `FEATURE_NAMES_FOR_SHAP` only 11 items | 13D SHAP values fail size check → fallback | Updated to 13 items |
| `_fallback_decision` uses `[0] * 11` | Shape mismatch after 13D expansion | Fixed to `[0] * 13` |
| `case_memory.py` hardcoded 11D vectors | Shape mismatch crash in cosine similarity | Extended to 13D |

### New Capabilities

| Feature | Description |
|---------|-------------|
| `street_similarity` (index 11) | Fuzzy match of street+building after normalization |
| `postal_match` (index 12) | Exact match of normalised postal codes |
| Cardinal number expansion | "11" ↔ "eleven" in `normalize_text()` |
| Missing European cities | 14 cities added to geocoding database (Strasbourg, Lyon, Frankfurt, etc.) |
| Full address in N-06 | street+district+postal now part of address_similarity |
| Street fields in OWSAlert | 8 new address fields flow from OWS through to N-06 |
