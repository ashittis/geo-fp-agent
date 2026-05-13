-- GEO Screening System — Phase 1 Database Schema
-- PostgreSQL 14+

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 1. Customers table — simulates bank customer records
CREATE TABLE IF NOT EXISTS customers (
    customer_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name TEXT NOT NULL,
    dob DATE,
    yob INTEGER,
    nationality VARCHAR(5),
    current_address TEXT,
    previous_address TEXT,
    previous_city TEXT,
    previous_country TEXT,
    city TEXT,
    country TEXT,
    address_last_updated TIMESTAMP DEFAULT NOW(),
    address_change_detected_at TIMESTAMP,
    address_change_processed BOOLEAN DEFAULT FALSE,
    risk_profile TEXT DEFAULT 'STANDARD'
);

-- 2. Watchlist table — sanctions and PEP lists
CREATE TABLE IF NOT EXISTS watchlist (
    watchlist_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name TEXT NOT NULL,
    aliases TEXT[] DEFAULT '{}',
    dob DATE,
    yob INTEGER,
    entity_type VARCHAR(20) DEFAULT 'INDIVIDUAL',
    list_source VARCHAR(50),
    city TEXT,
    country TEXT,
    sanction_type TEXT,
    risk_level INTEGER DEFAULT 1,
    ctrp_flag BOOLEAN DEFAULT FALSE
);

-- 3. CTRP locations — high-risk sanctioned cities
CREATE TABLE IF NOT EXISTS ctrp_locations (
    id SERIAL PRIMARY KEY,
    city TEXT NOT NULL,
    country TEXT NOT NULL,
    risk_score INTEGER DEFAULT 1
);

-- 4. Alerts — generated before processing
CREATE TABLE IF NOT EXISTS alerts (
    alert_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    customer_id UUID REFERENCES customers(customer_id),
    watchlist_id UUID REFERENCES watchlist(watchlist_id),
    alert_reason TEXT NOT NULL,
    rule_family VARCHAR(20),
    rule_code VARCHAR(20),
    match_fields JSONB,
    match_score FLOAT,
    status TEXT NOT NULL DEFAULT 'NEW',
    created_at TIMESTAMP DEFAULT NOW()
);

-- 5. Historical cases — processed alerts with features and decisions
CREATE TABLE IF NOT EXISTS historical_cases (
    case_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    alert_id UUID,
    customer_id UUID,
    watchlist_id UUID,
    customer_city TEXT,
    customer_country TEXT,
    watchlist_city TEXT,
    watchlist_country TEXT,
    distance_km FLOAT,
    distance_norm FLOAT,
    country_match INTEGER,
    city_match INTEGER,
    region_match INTEGER,
    diaspora_probability FLOAT,
    ctrp_triggered INTEGER,
    historical_fp_similarity FLOAT,
    address_similarity FLOAT,
    city_pair_key TEXT,
    risk_score FLOAT,
    final_decision TEXT,
    analyst_label INTEGER,
    analyst_feedback TEXT,
    border_proximity INTEGER DEFAULT 0,
    metro_cluster_match INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW()
);

-- 6. City coordinates — geocoding lookup table
CREATE TABLE IF NOT EXISTS city_coordinates (
    id SERIAL PRIMARY KEY,
    city TEXT NOT NULL,
    country TEXT NOT NULL,
    lat FLOAT NOT NULL,
    lon FLOAT NOT NULL,
    population INTEGER DEFAULT 0,
    region TEXT DEFAULT ''
);

-- 7. Migration matrix — diaspora probabilities
CREATE TABLE IF NOT EXISTS migration_matrix (
    id SERIAL PRIMARY KEY,
    origin_country TEXT NOT NULL,
    destination_country TEXT NOT NULL,
    diaspora_probability FLOAT NOT NULL
);

-- 8. Country risk — high-risk country classifications
CREATE TABLE IF NOT EXISTS country_risk (
    country_code VARCHAR(5) PRIMARY KEY,
    risk_level VARCHAR(10) NOT NULL,
    risk_category VARCHAR(30) NOT NULL,
    list_source VARCHAR(50)
);

-- 9. Alert audit log — tracks status transitions
CREATE TABLE IF NOT EXISTS alert_audit_log (
    id SERIAL PRIMARY KEY,
    alert_id UUID REFERENCES alerts(alert_id),
    old_status TEXT,
    new_status TEXT,
    actor TEXT DEFAULT 'SYSTEM',
    reason TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- ── Additive schema migrations ──────────────────────────────────────────────
-- Granular address fields for customers
ALTER TABLE customers
  ADD COLUMN IF NOT EXISTS flat_or_apt_num   VARCHAR(100),
  ADD COLUMN IF NOT EXISTS house_or_building VARCHAR(100),
  ADD COLUMN IF NOT EXISTS street            VARCHAR(500),
  ADD COLUMN IF NOT EXISTS district          VARCHAR(200),
  ADD COLUMN IF NOT EXISTS state_or_province VARCHAR(200),
  ADD COLUMN IF NOT EXISTS postal_code       VARCHAR(50),
  ADD COLUMN IF NOT EXISTS addr_hash         VARCHAR(64);

-- Granular address fields + effectiveness dates for watchlist
ALTER TABLE watchlist
  ADD COLUMN IF NOT EXISTS wtchlst_entr_id   VARCHAR(50),
  ADD COLUMN IF NOT EXISTS flat_or_apt_num   VARCHAR(100),
  ADD COLUMN IF NOT EXISTS house_or_building VARCHAR(100),
  ADD COLUMN IF NOT EXISTS street            VARCHAR(500),
  ADD COLUMN IF NOT EXISTS district          VARCHAR(200),
  ADD COLUMN IF NOT EXISTS state_or_province VARCHAR(200),
  ADD COLUMN IF NOT EXISTS postal_code       VARCHAR(50),
  ADD COLUMN IF NOT EXISTS addr_hash         VARCHAR(64),
  ADD COLUMN IF NOT EXISTS eff_from_dt       TIMESTAMP DEFAULT '2024-01-01 00:00:00',
  ADD COLUMN IF NOT EXISTS eff_to_dt         TIMESTAMP DEFAULT '9999-12-31 00:00:00';

-- Indexes for query performance
CREATE INDEX IF NOT EXISTS idx_audit_alert ON alert_audit_log(alert_id);
CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status);
CREATE INDEX IF NOT EXISTS idx_alerts_customer ON alerts(customer_id);
CREATE INDEX IF NOT EXISTS idx_historical_city_pair ON historical_cases(city_pair_key);
CREATE INDEX IF NOT EXISTS idx_historical_created ON historical_cases(created_at);
CREATE INDEX IF NOT EXISTS idx_city_coords_lookup ON city_coordinates(city, country);
CREATE INDEX IF NOT EXISTS idx_migration_lookup ON migration_matrix(origin_country, destination_country);
CREATE INDEX IF NOT EXISTS idx_ctrp_city ON ctrp_locations(city);
CREATE INDEX IF NOT EXISTS idx_watchlist_name ON watchlist(name);
CREATE INDEX IF NOT EXISTS idx_customers_name ON customers(name);
CREATE INDEX IF NOT EXISTS idx_customers_address_change ON customers(address_change_processed, address_change_detected_at);
CREATE INDEX IF NOT EXISTS idx_alerts_rule_code ON alerts(rule_code);
CREATE INDEX IF NOT EXISTS idx_watchlist_country ON watchlist(country);
CREATE INDEX IF NOT EXISTS idx_watchlist_city ON watchlist(city);
CREATE INDEX IF NOT EXISTS idx_watchlist_effectiveness ON watchlist(eff_from_dt, eff_to_dt);
CREATE INDEX IF NOT EXISTS idx_watchlist_entr_id ON watchlist(wtchlst_entr_id);

-- 13D feature vector expansion: add street_similarity and postal_match to historical_cases
ALTER TABLE historical_cases
  ADD COLUMN IF NOT EXISTS street_similarity FLOAT DEFAULT 0.0,
  ADD COLUMN IF NOT EXISTS postal_match      FLOAT DEFAULT 0.0;
