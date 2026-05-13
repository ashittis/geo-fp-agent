"""
Centralized configuration for all GEO False Positive Agent thresholds and constants.

All hardcoded values across the codebase are consolidated here for easy tuning.
"""

# ── Decision Engine (N-09) ──────────────────────────────────────
SUPPRESS_THRESHOLD = 0.30
ESCALATE_THRESHOLD = 0.60

# ── OWS Rules Engine ────────────────────────────────────────────
NAME_MATCH_THRESHOLD = 0.75
DOB_TOLERANCE_YEARS = 2

# ── Case Memory (N-07) ─────────────────────────────────────────
K_NEIGHBORS = 20
MEMORY_VECTOR_WEIGHT = 0.6
MEMORY_PAIR_WEIGHT = 0.4

# ── Feature Builder (N-06) ─────────────────────────────────────
ADDRESS_SIM_TFIDF_WEIGHT = 0.7
ADDRESS_SIM_LEV_WEIGHT = 0.3
DISTANCE_NORM_MAX = 5000.0

# ── Geo Rules (N-05) ───────────────────────────────────────────
MEGA_CITY_THRESHOLD = 10_000_000
DIASPORA_PLAUSIBLE_THRESHOLD = 0.25
BORDER_PROXIMITY_KM = 100
SANCTIONS_PROXIMITY_KM = 200

# ── Monitor ─────────────────────────────────────────────────────
POLL_INTERVAL_DEFAULT = 5.0
POLL_BATCH_SIZE = 50

# ── Geocoder ────────────────────────────────────────────────────
LRU_CACHE_SIZE = 4096

# ── XGBoost ─────────────────────────────────────────────────────
XGBOOST_N_ESTIMATORS = 200
XGBOOST_MAX_DEPTH = 6
XGBOOST_LEARNING_RATE = 0.05

# ── String Normalisation ─────────────────────────────────────────
# Regex to detect inter-character spacing: "s a l e m" or "L I S B O N"
# Matches: single non-space chars separated by exactly one space
INTER_CHAR_SPACE_RE = r"^(\S )+\S$"

# Geographic/administrative noise words stripped before similarity scoring
NOISE_STOPWORDS = {
    "city", "of", "the", "greater", "area", "district", "municipality",
    "governorate", "province", "region", "zone", "sector", "ward",
    "taluk", "tehsil", "thana", "town", "village", "suburb", "county",
    "state", "republic", "democratic",
}
