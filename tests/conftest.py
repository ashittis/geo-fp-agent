"""
Shared test fixtures.

All tests use CSV fallback mode — no PostgreSQL required.
"""

import os
import sys
import pytest

# Ensure project root is on sys.path
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


@pytest.fixture
def geocoder():
    from modules.geocoder import Geocoder
    gc = Geocoder()
    gc.load_from_csv()
    return gc


@pytest.fixture
def rule_engine():
    from modules.geo_rules import GeoRuleEngine
    engine = GeoRuleEngine()
    engine.load_from_csv()
    return engine


@pytest.fixture
def migration():
    from modules.feature_builder import MigrationLookup
    m = MigrationLookup()
    m.load_from_csv()
    return m


@pytest.fixture
def case_memory():
    from modules.case_memory import CaseMemory
    mem = CaseMemory()
    mem.load_from_csv()
    return mem


@pytest.fixture
def geo_agent():
    from agents.geo_agent import GeoAgent
    return GeoAgent(use_db=False)
