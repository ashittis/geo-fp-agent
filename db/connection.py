"""
Database Connection Module

Provides PostgreSQL connection pooling using psycopg2.
Configuration via environment variables or .env file.
"""

import os
import psycopg2
from psycopg2 import pool
from contextlib import contextmanager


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
    """Run schema.sql to create all tables and indexes."""
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(schema_path, "r", encoding="utf-8") as f:
        sql = f.read()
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
        print(f"Database connection failed: {e}")
        return False
