"""
Database Connection Module

Provides PostgreSQL connection pooling using psycopg2.
Configuration via environment variables or .env file.
"""

import os
import psycopg2
from psycopg2 import pool
from contextlib import contextmanager
from dotenv import load_dotenv

from utils.logging_config import get_logger

logger = get_logger(__name__)

# Load environment variables from the .env file
load_dotenv()

# Default connection parameters — override via environment variables
DB_CONFIG = {
    "dbname": os.getenv("GEO_DB_NAME", "geo_screening_system"),
    "user": os.getenv("GEO_DB_USER", "postgres"),
    "password": os.getenv("GEO_DB_PASSWORD", "postgres"),
    "host": os.getenv("GEO_DB_HOST", "localhost"),
    "port": os.getenv("GEO_DB_PORT", "5432"),
}

_pool = None


def get_pool(minconn: int = 2, maxconn: int = 10) -> pool.SimpleConnectionPool:
    """Get or create the connection pool (singleton)."""
    global _pool
    if _pool is None or _pool.closed:
        _pool = pool.SimpleConnectionPool(minconn, maxconn, **DB_CONFIG)
    return _pool


def close_pool():
    """Close the connection pool."""
    global _pool
    if _pool and not _pool.closed:
        _pool.closeall()
        _pool = None


@contextmanager
def get_connection():
    """Context manager that provides a connection from the pool."""
    p = get_pool()
    conn = p.getconn()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        p.putconn(conn)


@contextmanager
def get_cursor():
    """Context manager that provides a cursor with auto-commit."""
    with get_connection() as conn:
        cursor = conn.cursor()
        try:
            yield cursor
        finally:
            cursor.close()


def init_schema():
    """Run schema.sql to create all tables and indexes.

    Handles migration of new columns on existing databases by running
    ALTER TABLE statements with savepoints before the full schema SQL.
    """
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(schema_path, "r", encoding="utf-8") as f:
        sql = f.read()

    # Step 1: Migrate new columns on existing tables (using savepoints
    # so individual failures don't abort the transaction)
    _migrate_columns = [
        ("historical_cases", "border_proximity INTEGER DEFAULT 0"),
        ("historical_cases", "metro_cluster_match INTEGER DEFAULT 0"),
        ("customers", "yob INTEGER"),
        ("customers", "previous_city TEXT"),
        ("customers", "previous_country TEXT"),
        ("customers", "address_change_detected_at TIMESTAMP"),
        ("customers", "address_change_processed BOOLEAN DEFAULT FALSE"),
        ("watchlist", "yob INTEGER"),
        ("watchlist", "entity_type VARCHAR(20) DEFAULT 'INDIVIDUAL'"),
        ("watchlist", "list_source VARCHAR(50)"),
        ("alerts", "rule_family VARCHAR(20)"),
        ("alerts", "rule_code VARCHAR(20)"),
        ("alerts", "match_fields JSONB"),
        ("alerts", "match_score FLOAT"),
    ]

    with get_connection() as conn:
        cursor = conn.cursor()
        for table, col in _migrate_columns:
            col_name = col.split()[0]
            try:
                cursor.execute(f"SAVEPOINT sp_{table}_{col_name}")
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN {col}")
                cursor.execute(f"RELEASE SAVEPOINT sp_{table}_{col_name}")
            except Exception:
                cursor.execute(f"ROLLBACK TO SAVEPOINT sp_{table}_{col_name}")
        cursor.close()

    # Step 2: Run full schema SQL (CREATE TABLE IF NOT EXISTS, indexes, etc.)
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(sql)
        cursor.close()


def test_connection() -> bool:
    """Test database connectivity."""
    try:
        with get_cursor() as cur:
            cur.execute("SELECT 1")
            return cur.fetchone()[0] == 1
    except Exception as e:
        logger.error("Database connection failed: %s", e)
        return False
