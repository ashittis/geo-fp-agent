-- GEO Screening System — Phase 1 Database Schema
-- PostgreSQL 14+

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- 1. Customers table — simulates bank customer records
CREATE TABLE IF NOT EXISTS customers (
    customer_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name TEXT NOT NULL,
    dob DATE,
    nationality TEXT,
    current_address TEXT,
    previous_address TEXT,
    city TEXT,
    country TEXT,
    address_last_updated TIMESTAMP DEFAULT NOW(),
    risk_profile TEXT DEFAULT 'STANDARD'
);

-- 2. Watchlist table — sanctions and PEP lists
CREATE TABLE IF NOT EXISTS watchlist (
    watchlist_id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name TEXT NOT NULL,
    aliases TEXT[] DEFAULT '{}',
    dob DATE,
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

-- Indexes for query performance
CREATE INDEX IF NOT EXISTS idx_alerts_status ON alerts(status);
CREATE INDEX IF NOT EXISTS idx_alerts_customer ON alerts(customer_id);
CREATE INDEX IF NOT EXISTS idx_historical_city_pair ON historical_cases(city_pair_key);
CREATE INDEX IF NOT EXISTS idx_historical_created ON historical_cases(created_at);
CREATE INDEX IF NOT EXISTS idx_city_coords_lookup ON city_coordinates(city, country);
CREATE INDEX IF NOT EXISTS idx_migration_lookup ON migration_matrix(origin_country, destination_country);
CREATE INDEX IF NOT EXISTS idx_ctrp_city ON ctrp_locations(city);
CREATE INDEX IF NOT EXISTS idx_watchlist_name ON watchlist(name);
CREATE INDEX IF NOT EXISTS idx_customers_name ON customers(name);
