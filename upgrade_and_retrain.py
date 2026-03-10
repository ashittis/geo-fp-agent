"""
Upgrade script: Run this ONCE after the 9D -> 11D feature vector expansion.

Steps:
  1. Add new columns to PostgreSQL historical_cases table
  2. Regenerate the synthetic training dataset (with border_proximity + metro_cluster_match)
  3. Retrain the XGBoost model on the new 11D feature vector
  4. Re-seed the database with fresh data

Usage:
    python upgrade_and_retrain.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))


def step1_upgrade_schema():
    """Add border_proximity and metro_cluster_match columns to historical_cases."""
    print("\n[Step 1/4] Upgrading database schema...")
    try:
        import psycopg2
        conn = psycopg2.connect(
            dbname=os.environ.get("GEO_DB_NAME", "geo_screening_system"),
            user=os.environ.get("GEO_DB_USER", "postgres"),
            password=os.environ.get("GEO_DB_PASSWORD", "postgres"),
            host=os.environ.get("GEO_DB_HOST", "localhost"),
            port=os.environ.get("GEO_DB_PORT", "5432"),
        )
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("ALTER TABLE historical_cases ADD COLUMN IF NOT EXISTS border_proximity INTEGER DEFAULT 0")
        cur.execute("ALTER TABLE historical_cases ADD COLUMN IF NOT EXISTS metro_cluster_match INTEGER DEFAULT 0")
        cur.execute("UPDATE historical_cases SET border_proximity = 0 WHERE border_proximity IS NULL")
        cur.execute("UPDATE historical_cases SET metro_cluster_match = 0 WHERE metro_cluster_match IS NULL")
        cur.close()
        conn.close()
        print("  Schema upgraded: added border_proximity, metro_cluster_match columns")
    except Exception as e:
        print(f"  Warning: Could not upgrade schema: {e}")
        print("  (This is OK if running in CSV mode or if columns already exist)")


def step2_regenerate_dataset():
    """Regenerate the synthetic training dataset with new features."""
    print("\n[Step 2/4] Regenerating training dataset...")
    from training.generate_dataset import generate_dataset, save_dataset
    records = generate_dataset(n_samples=1200, seed=42)
    save_dataset(records)
    print("  Dataset regenerated with 11D features (border_proximity + metro_cluster_match)")


def step3_retrain_model():
    """Retrain the XGBoost model on the new 11D feature vector."""
    print("\n[Step 3/4] Retraining XGBoost model...")
    from training.train_model import train
    train()
    print("  Model retrained on 11D feature vector")


def step4_reseed_database():
    """Re-seed the database with fresh data including new columns."""
    print("\n[Step 4/4] Re-seeding database...")
    try:
        from db.seed_data import seed_all
        seed_all()
        print("  Database re-seeded")
    except Exception as e:
        print(f"  Warning: Could not re-seed database: {e}")
        print("  (This is OK if running in CSV mode)")


if __name__ == "__main__":
    print("=" * 60)
    print("  GEO-FP-Agent: 9D -> 11D Upgrade & Retrain")
    print("=" * 60)

    step1_upgrade_schema()
    step2_regenerate_dataset()
    step3_retrain_model()
    step4_reseed_database()

    print("\n" + "=" * 60)
    print("  Upgrade complete! You can now run: python main.py")
    print("=" * 60)
