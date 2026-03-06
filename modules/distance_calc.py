"""
Distance Calculation Module (N-04)

Computes great-circle distance using the Haversine formula
and categorises into distance buckets.
"""

from math import radians, cos, sin, asin, sqrt
from dataclasses import dataclass
from enum import Enum


class DistanceCategory(Enum):
    SAME_CITY = "SAME_CITY"          # 0-50 km
    SAME_REGION = "SAME_REGION"      # 50-300 km
    SAME_COUNTRY = "SAME_COUNTRY"    # 300-800 km
    CROSS_BORDER = "CROSS_BORDER"    # > 800 km
    UNKNOWN = "UNKNOWN"


@dataclass
class DistanceResult:
    distance_km: float
    distance_norm: float  # min(distance_km / 5000, 1.0)
    category: DistanceCategory


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Compute great-circle distance between two points on Earth.

    Uses the Haversine formula with Earth radius R = 6371 km.
    Returns distance in kilometres.
    """
    R = 6371.0  # Earth radius in km
    phi1, phi2 = radians(lat1), radians(lat2)
    delta_phi = radians(lat2 - lat1)
    delta_lambda = radians(lon2 - lon1)

    a = sin(delta_phi / 2) ** 2 + cos(phi1) * cos(phi2) * sin(delta_lambda / 2) ** 2
    c = 2 * asin(sqrt(a))

    return R * c


def categorise_distance(distance_km: float) -> DistanceCategory:
    """Bucket distance into geographic categories."""
    if distance_km < 50:
        return DistanceCategory.SAME_CITY
    elif distance_km < 300:
        return DistanceCategory.SAME_REGION
    elif distance_km < 800:
        return DistanceCategory.SAME_COUNTRY
    else:
        return DistanceCategory.CROSS_BORDER


def compute_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> DistanceResult:
    """
    Full distance computation: Haversine + normalisation + categorisation.

    Returns DistanceResult with raw km, normalised [0,1], and category.
    """
    dist = haversine(lat1, lon1, lat2, lon2)
    return DistanceResult(
        distance_km=round(dist, 1),
        distance_norm=min(dist / 5000.0, 1.0),
        category=categorise_distance(dist),
    )
