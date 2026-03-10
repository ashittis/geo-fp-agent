"""
Geo Feature Builder (N-06)

Assembles the 11-dimensional float feature vector from pipeline outputs,
diaspora lookup, and address similarity computation.

Phase 1: Migration data loaded from PostgreSQL.
"""

import re
from collections import Counter

from .geo_rules import RuleSignals
from .distance_calc import DistanceResult

# Feature names in order — used for ML input and SHAP
FEATURE_NAMES = [
    "distance_km",
    "distance_norm",
    "country_match",
    "city_match",
    "region_match",
    "diaspora_probability",
    "ctrp_triggered",
    "historical_fp_similarity",
    "address_similarity",
    "border_proximity",
    "metro_cluster_match",
]


class MigrationLookup:
    """Loads migration matrix and provides diaspora probability lookups."""

    def __init__(self):
        self._matrix: dict[str, float] = {}
        self._loaded = False

    def load_from_db(self):
        """Load migration matrix from PostgreSQL."""
        from db.queries import get_all_migration_data
        self._matrix = get_all_migration_data()
        self._loaded = True

    def load_from_csv(self):
        """Fallback: Load from CSV (for training/offline use)."""
        import csv
        import os

        data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
        csv_path = os.path.join(data_dir, "migration_matrix.csv")
        if os.path.exists(csv_path):
            with open(csv_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                for row in reader:
                    key = f"{row['origin_country']}|{row['destination_country']}"
                    self._matrix[key] = float(row["diaspora_probability"])
        self._loaded = True

    def get_diaspora_probability(self, origin_country: str, destination_country: str) -> float:
        """P(person from origin resides in destination). Returns 0.01 if unknown."""
        if not self._loaded:
            self.load_from_csv()
        key = f"{origin_country}|{destination_country}"
        return self._matrix.get(key, 0.01)


def compute_address_similarity(addr1: str, addr2: str) -> float:
    """
    Token-level similarity blending TF-IDF cosine and normalised Levenshtein.

    Formula: 0.7 * tfidf_cosine + 0.3 * (1 - normalised_levenshtein)
    """
    # Simplified TF-IDF cosine using token overlap
    tokens1 = set(re.findall(r'\w+', addr1.lower()))
    tokens2 = set(re.findall(r'\w+', addr2.lower()))

    if not tokens1 or not tokens2:
        return 0.0

    # Token-based cosine similarity (bag of words)
    all_tokens = tokens1 | tokens2
    vec1 = Counter({t: 1 for t in tokens1})
    vec2 = Counter({t: 1 for t in tokens2})

    dot = sum(vec1[t] * vec2[t] for t in all_tokens)
    mag1 = sum(v ** 2 for v in vec1.values()) ** 0.5
    mag2 = sum(v ** 2 for v in vec2.values()) ** 0.5

    tfidf_cosine = dot / (mag1 * mag2) if (mag1 * mag2) > 0 else 0.0

    # Normalised Levenshtein distance
    s1, s2 = addr1.lower(), addr2.lower()
    lev = _levenshtein(s1, s2)
    max_len = max(len(s1), len(s2), 1)
    norm_lev = lev / max_len

    return 0.7 * tfidf_cosine + 0.3 * (1.0 - norm_lev)


def _levenshtein(s1: str, s2: str) -> int:
    """Compute Levenshtein edit distance between two strings."""
    if len(s1) < len(s2):
        return _levenshtein(s2, s1)
    if len(s2) == 0:
        return len(s1)

    prev_row = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        curr_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = prev_row[j + 1] + 1
            deletions = curr_row[j] + 1
            substitutions = prev_row[j] + (c1 != c2)
            curr_row.append(min(insertions, deletions, substitutions))
        prev_row = curr_row

    return prev_row[-1]


def build_feature_vector(
    distance: DistanceResult,
    signals: RuleSignals,
    diaspora_prob: float,
    hist_fp_similarity: float,
    address_similarity: float,
) -> list[float]:
    """
    Assemble the 11-dimensional feature vector.

    Order matches FEATURE_NAMES constant.
    """
    return [
        distance.distance_km,
        distance.distance_norm,
        float(signals.country_match),
        float(signals.city_match),
        float(signals.region_match),
        diaspora_prob,
        float(signals.ctrp_triggered),
        hist_fp_similarity,
        address_similarity,
        float(signals.border_proximity),
        float(signals.metro_cluster_match),
    ]
