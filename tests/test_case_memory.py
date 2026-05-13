"""Tests for N-07 Historical Case Memory."""

import numpy as np
from modules.case_memory import CaseMemory


def test_empty_memory_returns_default():
    mem = CaseMemory()
    result = mem.query([0.5] * 11)
    assert result.strategy == "no_history"
    assert result.hist_fp_similarity == 0.5


def test_add_and_query():
    mem = CaseMemory()
    # Add a FP case
    mem.add_case([1000, 0.5, 0, 0, 0, 0.1, 0, 0.5, 0.1, 0, 0], label=0, city_pair_key="a|X::b|Y")
    # Add a TP case
    mem.add_case([10, 0.01, 1, 1, 1, 0.5, 0, 0.5, 0.9, 0, 0], label=1, city_pair_key="c|X::d|Y")

    result = mem.query([1000, 0.5, 0, 0, 0, 0.1, 0, 0.5, 0.1, 0, 0], k=5)
    assert result.num_neighbours > 0


def test_city_pair_exact_lookup():
    mem = CaseMemory()
    key = "london|GB::kabul|AF"
    mem.add_case([1000, 0.5, 0, 0, 0, 0.1, 0, 0.5, 0.1, 0, 0], label=0, city_pair_key=key)
    mem.add_case([1000, 0.5, 0, 0, 0, 0.1, 0, 0.5, 0.1, 0, 0], label=0, city_pair_key=key)
    mem.add_case([10, 0.01, 1, 1, 1, 0.5, 0, 0.5, 0.9, 0, 0], label=1, city_pair_key="other|X::pair|Y")

    result = mem.query([1000, 0.5, 0, 0, 0, 0.1, 0, 0.5, 0.1, 0, 0], city_pair_key=key, k=5)
    assert result.strategy == "dual"
    assert result.num_pair_matches == 2
    assert result.pair_fp_ratio == 1.0  # both are FP


def test_temporal_isolation():
    mem = CaseMemory()
    mem.add_case([100, 0.1, 0, 0, 0, 0.1, 0, 0.5, 0.1, 0, 0], label=0, timestamp="2025-01-01")
    mem.add_case([100, 0.1, 0, 0, 0, 0.1, 0, 0.5, 0.1, 0, 0], label=1, timestamp="2025-06-01")

    # Query as of 2025-03-01 should only see first case
    result = mem.query([100, 0.1, 0, 0, 0, 0.1, 0, 0.5, 0.1, 0, 0], k=10, alert_timestamp="2025-03-01")
    assert result.num_neighbours == 1


def test_memory_size():
    mem = CaseMemory()
    assert mem.size == 0
    mem.add_case([0] * 11, label=0)
    assert mem.size == 1
