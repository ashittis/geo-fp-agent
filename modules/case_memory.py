"""
Historical Case Memory (N-07)

Dual-strategy lookup: vector similarity + exact city-pair matching.
Phase 1: Loads from PostgreSQL historical_cases table with in-memory NumPy arrays.
"""

import csv
import os
from dataclasses import dataclass
from datetime import datetime

import numpy as np

import config


DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")


@dataclass
class MemoryResult:
    hist_fp_similarity: float
    vector_fp_ratio: float
    pair_fp_ratio: float
    num_neighbours: int
    num_pair_matches: int
    strategy: str  # "dual", "vector_only", "no_history"


class CaseMemory:
    """
    In-memory historical case store with dual-strategy lookup.

    Stores past alert feature vectors and analyst labels.
    Supports both vector cosine similarity and exact city-pair lookup.
    """

    def __init__(self):
        self._vectors: list[np.ndarray] = []
        self._labels: list[int] = []
        self._city_pairs: list[str] = []
        self._timestamps: list[str] = []

    def load_from_db(self, before_timestamp: datetime = None):
        """Load historical cases from PostgreSQL."""
        from db.queries import get_historical_cases_for_memory

        self._vectors.clear()
        self._labels.clear()
        self._city_pairs.clear()
        self._timestamps.clear()

        rows = get_historical_cases_for_memory(before_timestamp=before_timestamp)
        for row in rows:
            vec = np.array([
                float(row["distance_km"]),
                float(row["distance_norm"]),
                float(row["country_match"]),
                float(row["city_match"]),
                float(row["region_match"]),
                float(row["diaspora_probability"]),
                float(row["ctrp_triggered"]),
                float(row.get("historical_fp_similarity", 0.5)),
                float(row["address_similarity"]),
                float(row.get("border_proximity", 0)),
                float(row.get("metro_cluster_match", 0)),
                float(row.get("street_similarity", 0.0)),
                float(row.get("postal_match", 0.0)),
            ])
            self._vectors.append(vec)
            self._labels.append(int(row["analyst_label"]))
            self._city_pairs.append(row.get("city_pair_key", ""))
            ts = row.get("created_at", "")
            self._timestamps.append(str(ts) if ts else "")

    def load_from_csv(self, filepath: str = ""):
        """Fallback: Load historical cases from CSV."""
        if not filepath:
            filepath = os.path.join(DATA_DIR, "historical_cases.csv")
        if not os.path.exists(filepath):
            return

        with open(filepath, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                vec = np.array([
                    float(row["distance_km"]),
                    float(row["distance_norm"]),
                    float(row["country_match"]),
                    float(row["city_match"]),
                    float(row["region_match"]),
                    float(row["diaspora_probability"]),
                    float(row["ctrp_triggered"]),
                    float(row.get("historical_fp_similarity", 0.5)),
                    float(row["address_similarity"]),
                    float(row.get("border_proximity", 0)),
                    float(row.get("metro_cluster_match", 0)),
                    float(row.get("street_similarity", 0.0)),
                    float(row.get("postal_match", 0.0)),
                ])
                self._vectors.append(vec)
                self._labels.append(int(row["label"]))
                self._city_pairs.append(row.get("city_pair_key", ""))
                self._timestamps.append(row.get("review_timestamp", ""))

    def add_case(self, feature_vector: list[float], label: int,
                 city_pair_key: str = "", timestamp: str = ""):
        """Add a reviewed case to memory."""
        self._vectors.append(np.array(feature_vector))
        self._labels.append(label)
        self._city_pairs.append(city_pair_key)
        self._timestamps.append(timestamp)

    def query(self, feature_vector: list[float], city_pair_key: str = "",
              k: int = 20, alert_timestamp: str = "") -> MemoryResult:
        """
        Dual-strategy query: vector similarity + city-pair exact lookup.

        Temporal isolation: only uses cases with timestamp < alert_timestamp.
        """
        if not self._vectors:
            return MemoryResult(
                hist_fp_similarity=0.5,
                vector_fp_ratio=0.5,
                pair_fp_ratio=0.5,
                num_neighbours=0,
                num_pair_matches=0,
                strategy="no_history",
            )

        query_vec = np.array(feature_vector)

        # Filter by timestamp if provided (temporal isolation)
        valid_indices = list(range(len(self._vectors)))
        if alert_timestamp:
            valid_indices = [
                i for i in valid_indices
                if not self._timestamps[i] or self._timestamps[i] < alert_timestamp
            ]

        if not valid_indices:
            return MemoryResult(
                hist_fp_similarity=0.5,
                vector_fp_ratio=0.5,
                pair_fp_ratio=0.5,
                num_neighbours=0,
                num_pair_matches=0,
                strategy="no_history",
            )

        # Strategy 1: Vector similarity (cosine)
        vectors = np.array([self._vectors[i] for i in valid_indices])
        labels = [self._labels[i] for i in valid_indices]

        # Normalise for cosine similarity
        norms_db = np.linalg.norm(vectors, axis=1, keepdims=True)
        norms_db = np.where(norms_db == 0, 1, norms_db)
        norm_q = np.linalg.norm(query_vec)
        norm_q = norm_q if norm_q > 0 else 1.0

        cosine_sims = (vectors @ query_vec) / (norms_db.flatten() * norm_q)
        top_k_indices = np.argsort(cosine_sims)[-k:][::-1]

        top_k_labels = [labels[i] for i in top_k_indices]
        fp_count = sum(1 for l in top_k_labels if l == 0)
        vector_fp_ratio = fp_count / len(top_k_labels) if top_k_labels else 0.5

        # Strategy 2: Exact city-pair lookup
        pair_labels = []
        if city_pair_key:
            for i in valid_indices:
                if self._city_pairs[i] == city_pair_key:
                    pair_labels.append(self._labels[i])

        if pair_labels:
            pair_fp_ratio = sum(1 for l in pair_labels if l == 0) / len(pair_labels)
            combined = config.MEMORY_VECTOR_WEIGHT * vector_fp_ratio + config.MEMORY_PAIR_WEIGHT * pair_fp_ratio
            strategy = "dual"
        else:
            pair_fp_ratio = 0.0
            combined = vector_fp_ratio
            strategy = "vector_only"

        return MemoryResult(
            hist_fp_similarity=round(combined, 4),
            vector_fp_ratio=round(vector_fp_ratio, 4),
            pair_fp_ratio=round(pair_fp_ratio, 4),
            num_neighbours=len(top_k_labels),
            num_pair_matches=len(pair_labels),
            strategy=strategy,
        )

    @property
    def size(self) -> int:
        return len(self._vectors)
