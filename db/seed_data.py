"""
Seed Data Script

Populates the geo_screening_system database with:
  - City coordinates (from existing CSV data)
  - CTRP locations (from existing CSV data)
  - Migration matrix (from existing CSV data)
  - Watchlist entries (~1500 synthetic)
  - Customer records (~5000 synthetic)
  - Historical cases (~600 synthetic from existing CSV)
"""

import csv
import os
import sys
import uuid
import random
from datetime import date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from db.connection import get_cursor, get_connection, init_schema

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")

# ── Name pools ─────────────────────────────────────────────────────

NAMES_SOUTH_ASIA = [
    "Ahmed Khan", "Mohammed Ali", "Fatima Begum", "Rahul Sharma",
    "Priya Patel", "Abdul Rahman", "Sana Sheikh", "Vikram Singh",
    "Aisha Malik", "Hassan Ahmed", "Noor Fatima", "Raj Kumar",
    "Meera Devi", "Omar Farooq", "Zara Ali", "Imran Hussain",
    "Sunita Rani", "Arjun Reddy", "Kavita Gupta", "Tariq Mahmood",
    "Anwar Siddiqui", "Shabnam Akhtar", "Rajesh Verma", "Neha Joshi",
    "Faisal Qureshi", "Deepa Nair", "Bilal Ansari", "Pooja Mishra",
]
NAMES_MIDDLE_EAST = [
    "Mohammed Al-Rashid", "Fatima Al-Hassan", "Omar Said",
    "Layla Ibrahim", "Youssef Khalil", "Nadia Mansour",
    "Khalid Al-Farsi", "Amira Saleh", "Hassan Nasser",
    "Maryam Al-Qasimi", "Ali Haider", "Sara Mahmoud",
    "Abdullah Rashed", "Huda Karim", "Mustafa Jaber",
    "Jamal Othman", "Reem Al-Sayed", "Tariq Bashir",
]
NAMES_EUROPE = [
    "Hans Mueller", "Marie Dupont", "John Smith", "Anna Petrova",
    "Giuseppe Rossi", "Maria Garcia", "Jan Kowalski", "Sofia Andersen",
    "Pierre Martin", "Elena Ivanova", "Thomas Schmidt", "Laura Fernandez",
    "Patrick O'Brien", "Katarina Novak", "Henrik Larsson",
    "Klaus Fischer", "Isabelle Moreau", "Dmitri Volkov",
]
NAMES_EAST_ASIA = [
    "Wei Zhang", "Yuki Tanaka", "Min-Jun Kim", "Li Wei",
    "Chen Jing", "Takeshi Yamamoto", "Soo-Jin Park", "Wang Fang",
    "Kenji Sato", "Mei Lin", "Jin-Ho Lee", "Xiao Ming",
]
NAMES_AFRICA = [
    "Ibrahim Osman", "Amina Mohammed", "Kofi Asante", "Fatou Diallo",
    "Samuel Okafor", "Grace Muthoni", "Moussa Diop", "Zainab Abdullahi",
    "Chidi Eze", "Halima Yusuf", "Kwame Mensah", "Aisha Bello",
]
NAMES_AMERICAS = [
    "Carlos Rodriguez", "Maria Fernanda", "Jose Hernandez",
    "Ana Lucia Perez", "Miguel Santos", "Isabella Morales",
    "Roberto Silva", "Carmen Vega", "Diego Torres", "Valentina Cruz",
]

ALL_NAMES = (NAMES_SOUTH_ASIA + NAMES_MIDDLE_EAST + NAMES_EUROPE +
             NAMES_EAST_ASIA + NAMES_AFRICA + NAMES_AMERICAS)

REGION_NAMES = {
    "South Asia": NAMES_SOUTH_ASIA,
    "Central Asia": NAMES_SOUTH_ASIA,
    "Middle East": NAMES_MIDDLE_EAST,
    "Western Europe": NAMES_EUROPE,
    "Eastern Europe": NAMES_EUROPE,
    "East Asia": NAMES_EAST_ASIA,
    "Southeast Asia": NAMES_EAST_ASIA,
    "North America": NAMES_AMERICAS,
    "South America": NAMES_AMERICAS,
    "Africa": NAMES_AFRICA,
    "Caribbean": NAMES_AMERICAS,
    "Oceania": NAMES_EUROPE,
}

# Country to full name mapping for readable addresses
COUNTRY_NAMES = {
    "IN": "India", "PK": "Pakistan", "AF": "Afghanistan", "SY": "Syria",
    "IR": "Iran", "IQ": "Iraq", "DE": "Germany", "GB": "United Kingdom",
    "FR": "France", "US": "United States", "TR": "Turkey", "SA": "Saudi Arabia",
    "AE": "UAE", "EG": "Egypt", "NG": "Nigeria", "KE": "Kenya",
    "ZA": "South Africa", "BR": "Brazil", "CN": "China", "JP": "Japan",
    "KR": "South Korea", "KP": "North Korea", "RU": "Russia", "SE": "Sweden",
    "NL": "Netherlands", "CA": "Canada", "AU": "Australia", "LB": "Lebanon",
    "JO": "Jordan", "SO": "Somalia", "SD": "Sudan", "LY": "Libya",
    "CU": "Cuba", "BD": "Bangladesh", "NP": "Nepal", "CL": "Chile",
    "IT": "Italy", "ES": "Spain", "PT": "Portugal", "NO": "Norway",
    "DK": "Denmark", "FI": "Finland", "IS": "Iceland", "PL": "Poland",
    "CZ": "Czech Republic", "HU": "Hungary", "RO": "Romania", "UA": "Ukraine",
    "AT": "Austria", "CH": "Switzerland", "BE": "Belgium", "GR": "Greece",
    "TH": "Thailand", "ID": "Indonesia", "PH": "Philippines", "VN": "Vietnam",
    "SG": "Singapore", "MY": "Malaysia", "MX": "Mexico", "CO": "Colombia",
    "PE": "Peru", "AR": "Argentina", "QA": "Qatar", "KW": "Kuwait",
    "OM": "Oman", "BH": "Bahrain", "GY": "Guyana", "CR": "Costa Rica",
    "ET": "Ethiopia", "TN": "Tunisia", "MA": "Morocco", "DZ": "Algeria",
}

SANCTION_TYPES = ["SANCTIONS", "PEP", "ADVERSE_MEDIA", "TERRORIST", "NARCOTICS"]
RISK_PROFILES = ["LOW", "STANDARD", "MEDIUM", "HIGH"]
LIST_SOURCES = ["OFAC_SDN", "EU_SANCTIONS", "UN_CONSOLIDATED", "UK_HMT", "INTERPOL"]
ENTITY_NAMES = [
    "Al-Rashid Trading Co.", "Tehran Import Export Ltd", "Damascus Steel Corp",
    "Pyongyang Finance Group", "Kabul Mining Associates", "Havana Shipping LLC",
    "Minsk Industrial Holdings", "Caracas Oil Services", "Mogadishu Trade Network",
    "Khartoum Resources Ltd", "Tripoli Maritime Co.", "Sanaa Agricultural Group",
]

HIGH_RISK_COUNTRIES = [
    ("AF", "HIGH", "SANCTIONS", "OFAC_SDN"),
    ("IR", "HIGH", "SANCTIONS", "OFAC_SDN"),
    ("KP", "HIGH", "SANCTIONS", "UN_CONSOLIDATED"),
    ("SY", "HIGH", "SANCTIONS", "EU_SANCTIONS"),
    ("IQ", "HIGH", "TERRORISM", "UN_CONSOLIDATED"),
    ("YE", "HIGH", "TERRORISM", "UN_CONSOLIDATED"),
    ("SO", "HIGH", "TERRORISM", "OFAC_SDN"),
    ("LY", "HIGH", "SANCTIONS", "EU_SANCTIONS"),
    ("SD", "HIGH", "SANCTIONS", "OFAC_SDN"),
    ("CU", "HIGH", "SANCTIONS", "OFAC_SDN"),
    ("VE", "HIGH", "SANCTIONS", "OFAC_SDN"),
    ("MM", "HIGH", "SANCTIONS", "UK_HMT"),
    ("BY", "HIGH", "SANCTIONS", "EU_SANCTIONS"),
    ("RU", "HIGH", "SANCTIONS", "EU_SANCTIONS"),
    ("LB", "HIGH", "TERRORISM", "UN_CONSOLIDATED"),
]


def seed_city_coordinates():
    """Load city_coordinates.csv into the city_coordinates table."""
    csv_path = os.path.join(DATA_DIR, "city_coordinates.csv")
    if not os.path.exists(csv_path):
        print("  WARNING: city_coordinates.csv not found, skipping.")
        return 0

    count = 0
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM city_coordinates")
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                cur.execute(
                    "INSERT INTO city_coordinates (city, country, lat, lon, population, region) "
                    "VALUES (%s, %s, %s, %s, %s, %s)",
                    (row["city"], row["country"], float(row["lat"]),
                     float(row["lon"]), int(row["population"]), row["region"]),
                )
                count += 1
        cur.close()
    print(f"  city_coordinates: {count} rows")
    return count


def seed_ctrp_locations():
    """Load ctrp_locations.csv into the ctrp_locations table."""
    csv_path = os.path.join(DATA_DIR, "ctrp_locations.csv")
    if not os.path.exists(csv_path):
        print("  WARNING: ctrp_locations.csv not found, skipping.")
        return 0

    count = 0
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM ctrp_locations")
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                risk_score = {"HIGH": 3, "MEDIUM": 2, "LOW": 1}.get(row["risk_level"], 1)
                cur.execute(
                    "INSERT INTO ctrp_locations (city, country, risk_score) "
                    "VALUES (%s, %s, %s)",
                    (row["city"], row["country"], risk_score),
                )
                count += 1
        cur.close()
    print(f"  ctrp_locations: {count} rows")
    return count


def seed_migration_matrix():
    """Load migration_matrix.csv into the migration_matrix table."""
    csv_path = os.path.join(DATA_DIR, "migration_matrix.csv")
    if not os.path.exists(csv_path):
        print("  WARNING: migration_matrix.csv not found, skipping.")
        return 0

    count = 0
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM migration_matrix")
        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                cur.execute(
                    "INSERT INTO migration_matrix (origin_country, destination_country, diaspora_probability) "
                    "VALUES (%s, %s, %s)",
                    (row["origin_country"], row["destination_country"],
                     float(row["diaspora_probability"])),
                )
                count += 1
        cur.close()
    print(f"  migration_matrix: {count} rows")
    return count


def _load_cities_from_csv() -> list[dict]:
    """Load city data for use in generating customers/watchlist."""
    csv_path = os.path.join(DATA_DIR, "city_coordinates.csv")
    cities = []
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cities.append(row)
    return cities


def seed_watchlist(n: int = 1500):
    """Generate synthetic watchlist entries."""
    random.seed(42)
    cities = _load_cities_from_csv()

    # CTRP countries for higher ctrp_flag probability
    ctrp_countries = {"AF", "SY", "IR", "IQ", "KP", "LY", "SO", "SD", "CU"}

    count = 0
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM watchlist")

        for i in range(n):
            city_data = random.choice(cities)
            region = city_data["region"]

            # 10% of entries are entities, 90% individuals
            is_entity = random.random() < 0.10
            if is_entity:
                name = random.choice(ENTITY_NAMES)
                entity_type = "ENTITY"
            else:
                name_pool = REGION_NAMES.get(region, ALL_NAMES)
                name = random.choice(name_pool)
                entity_type = "INDIVIDUAL"

            # Generate 0-2 aliases
            aliases = []
            if random.random() < 0.4:
                parts = name.split()
                if len(parts) >= 2:
                    aliases.append(parts[0] + " " + parts[-1][0] + ".")
                if random.random() < 0.3 and len(parts) >= 2:
                    aliases.append(parts[-1] + ", " + parts[0])

            dob_val = date(
                random.randint(1950, 2000),
                random.randint(1, 12),
                random.randint(1, 28),
            )
            yob_val = dob_val.year

            # Some watchlist entries have no DOB (10%)
            if random.random() < 0.10:
                dob_val = None
                yob_val = None

            country = city_data["country"]
            ctrp_flag = country in ctrp_countries

            cur.execute(
                "INSERT INTO watchlist "
                "(watchlist_id, name, aliases, dob, yob, entity_type, list_source, "
                " city, country, sanction_type, risk_level, ctrp_flag) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    str(uuid.uuid4()),
                    name,
                    aliases,
                    dob_val,
                    yob_val,
                    entity_type,
                    random.choice(LIST_SOURCES),
                    city_data["city"],
                    country,
                    random.choice(SANCTION_TYPES),
                    random.randint(1, 5),
                    ctrp_flag,
                ),
            )
            count += 1

        cur.close()
    print(f"  watchlist: {count} rows")
    return count


def seed_customers(n: int = 5000):
    """Generate synthetic customer records."""
    random.seed(123)
    cities = _load_cities_from_csv()

    count = 0
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM customers")

        for i in range(n):
            city_data = random.choice(cities)
            region = city_data["region"]
            name_pool = REGION_NAMES.get(region, ALL_NAMES)
            name = random.choice(name_pool)

            dob = date(
                random.randint(1950, 2005),
                random.randint(1, 12),
                random.randint(1, 28),
            )

            country = city_data["country"]
            country_name = COUNTRY_NAMES.get(country, country)
            city_name = city_data["city"]
            address = f"{city_name}, {country_name}"

            # Some customers have previous addresses
            prev_address = None
            if random.random() < 0.3:
                prev_city_data = random.choice(cities)
                prev_country_name = COUNTRY_NAMES.get(
                    prev_city_data["country"], prev_city_data["country"]
                )
                prev_address = f"{prev_city_data['city']}, {prev_country_name}"

            # Random address update time within last 2 years
            days_ago = random.randint(0, 730)
            addr_updated = datetime.now() - timedelta(days=days_ago)

            cur.execute(
                "INSERT INTO customers "
                "(customer_id, name, dob, yob, nationality, current_address, "
                " previous_address, city, country, address_last_updated, risk_profile) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    str(uuid.uuid4()),
                    name,
                    dob,
                    dob.year,
                    country,
                    address,
                    prev_address,
                    city_name,
                    country,
                    addr_updated,
                    random.choice(RISK_PROFILES),
                ),
            )
            count += 1

        cur.close()
    print(f"  customers: {count} rows")
    return count


def seed_historical_cases():
    """Load historical_cases.csv into the historical_cases table."""
    csv_path = os.path.join(DATA_DIR, "historical_cases.csv")
    if not os.path.exists(csv_path):
        print("  WARNING: historical_cases.csv not found, skipping.")
        return 0

    random.seed(99)
    count = 0
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM historical_cases")

        with open(csv_path, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                label = int(row["label"])
                # Map label to decision
                if label == 0:
                    decision = "SUPPRESSED"
                else:
                    decision = "ESCALATED"

                # Random created_at within last year
                days_ago = random.randint(30, 365)
                created = datetime.now() - timedelta(days=days_ago)

                cur.execute(
                    "INSERT INTO historical_cases "
                    "(case_id, customer_city, customer_country, "
                    " watchlist_city, watchlist_country, "
                    " distance_km, distance_norm, country_match, city_match, "
                    " region_match, diaspora_probability, ctrp_triggered, "
                    " historical_fp_similarity, address_similarity, "
                    " city_pair_key, risk_score, final_decision, "
                    " analyst_label, created_at) "
                    "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                    (
                        str(uuid.uuid4()),
                        row.get("customer_city", ""),
                        row.get("customer_country", ""),
                        row.get("watchlist_city", ""),
                        row.get("watchlist_country", ""),
                        float(row["distance_km"]),
                        float(row["distance_norm"]),
                        int(row["country_match"]),
                        int(row["city_match"]),
                        int(row["region_match"]),
                        float(row["diaspora_probability"]),
                        int(row["ctrp_triggered"]),
                        float(row.get("historical_fp_similarity", 0.5)),
                        float(row["address_similarity"]),
                        row.get("city_pair_key", ""),
                        float(row.get("distance_km", 0)) / 20000,  # rough risk score
                        decision,
                        label,
                        created,
                    ),
                )
                count += 1

        cur.close()
    print(f"  historical_cases: {count} rows")
    return count


def seed_country_risk():
    """Seed the country_risk table with high-risk countries."""
    count = 0
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM country_risk")
        for code, level, category, source in HIGH_RISK_COUNTRIES:
            cur.execute(
                "INSERT INTO country_risk (country_code, risk_level, risk_category, list_source) "
                "VALUES (%s, %s, %s, %s)",
                (code, level, category, source),
            )
            count += 1
        cur.close()
    print(f"  country_risk: {count} rows")
    return count


def seed_all():
    """Run all seed functions in order."""
    print("=" * 60)
    print("  GEO SCREENING SYSTEM -- Database Seeding")
    print("=" * 60)

    print("\n[1/8] Initializing schema...")
    init_schema()
    # Clear dependent tables first to avoid FK constraint violations
    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM historical_cases")
        cur.execute("DELETE FROM alerts")
        conn.commit()
    print("  Schema created. Existing alerts/cases cleared.")

    print("\n[2/8] Seeding city coordinates...")
    seed_city_coordinates()

    print("\n[3/8] Seeding CTRP locations...")
    seed_ctrp_locations()

    print("\n[4/8] Seeding migration matrix...")
    seed_migration_matrix()

    print("\n[5/8] Seeding country risk data...")
    seed_country_risk()

    print("\n[6/8] Seeding watchlist entries...")
    seed_watchlist(n=1500)

    print("\n[7/8] Seeding customer records...")
    seed_customers(n=5000)

    print("\n[8/8] Seeding historical cases...")
    seed_historical_cases()

    print("\n" + "=" * 60)
    print("  Database seeding complete.")
    print("=" * 60)


if __name__ == "__main__":
    seed_all()
