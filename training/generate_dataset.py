"""
Synthetic Dataset Generator

Generates 1200+ realistic OWS alert records with:
  - ~80% false positives, ~20% true matches
  - Geographic diversity across all continents
  - Edge cases: border cities, CTRP, common names, token suppression, metro clusters
"""

import csv
import os
import random
import sys

# Add parent to path for module imports
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from modules.normalization import normalise_address
from modules.geocoder import Geocoder
from modules.distance_calc import compute_distance, haversine
from modules.geo_rules import GeoRuleEngine
from modules.feature_builder import (
    MigrationLookup, compute_address_similarity, build_feature_vector,
    FEATURE_NAMES,
)
from utils.string_similarity import normalize_text as _nt

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")

# Name pools by region
NAMES_SOUTH_ASIA = [
    "Ahmed Khan", "Mohammed Ali", "Fatima Begum", "Rahul Sharma",
    "Priya Patel", "Abdul Rahman", "Sana Sheikh", "Vikram Singh",
    "Aisha Malik", "Hassan Ahmed", "Noor Fatima", "Raj Kumar",
    "Meera Devi", "Omar Farooq", "Zara Ali", "Imran Hussain",
    "Sunita Rani", "Arjun Reddy", "Kavita Gupta", "Tariq Mahmood",
]
NAMES_MIDDLE_EAST = [
    "Mohammed Al-Rashid", "Fatima Al-Hassan", "Omar Said",
    "Layla Ibrahim", "Youssef Khalil", "Nadia Mansour",
    "Khalid Al-Farsi", "Amira Saleh", "Hassan Nasser",
    "Maryam Al-Qasimi", "Ali Haider", "Sara Mahmoud",
    "Abdullah Rashed", "Huda Karim", "Mustafa Jaber",
]
NAMES_EUROPE = [
    "Hans Mueller", "Marie Dupont", "John Smith", "Anna Petrova",
    "Giuseppe Rossi", "Maria Garcia", "Jan Kowalski", "Sofia Andersen",
    "Pierre Martin", "Elena Ivanova", "Thomas Schmidt", "Laura Fernandez",
    "Patrick O'Brien", "Katarina Novak", "Henrik Larsson",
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

# City-country pairs for scenario generation
CITIES = {
    "IN": ["Mumbai", "Delhi", "Kolkata", "Chennai", "Bangalore", "Hyderabad", "Ahmedabad", "Pune", "Jaipur"],
    "PK": ["Karachi", "Lahore", "Islamabad", "Peshawar"],
    "AF": ["Kabul", "Herat", "Kandahar", "Mazar-i-Sharif"],
    "SY": ["Damascus", "Aleppo", "Homs"],
    "IR": ["Tehran", "Isfahan", "Tabriz"],
    "IQ": ["Baghdad", "Basra", "Mosul"],
    "DE": ["Berlin", "Munich", "Hamburg", "Frankfurt", "Cologne"],
    "GB": ["London", "Manchester", "Birmingham", "Edinburgh", "Glasgow"],
    "FR": ["Paris", "Lyon", "Marseille", "Strasbourg"],
    "US": ["New York", "Los Angeles", "Chicago", "Houston", "Washington", "San Francisco", "Miami", "Springfield"],
    "TR": ["Istanbul", "Ankara"],
    "SA": ["Riyadh", "Jeddah"],
    "AE": ["Dubai", "Abu Dhabi", "Sharjah"],
    "EG": ["Cairo", "Alexandria"],
    "NG": ["Lagos"],
    "KE": ["Nairobi"],
    "ZA": ["Johannesburg", "Cape Town"],
    "BR": ["Sao Paulo", "Rio de Janeiro"],
    "CN": ["Beijing", "Shanghai", "Guangzhou", "Shenzhen"],
    "JP": ["Tokyo", "Osaka"],
    "KR": ["Seoul"],
    "KP": ["Pyongyang"],
    "RU": ["Moscow", "Saint Petersburg"],
    "SE": ["Stockholm"],
    "NL": ["Amsterdam"],
    "CA": ["Toronto", "Vancouver"],
    "AU": ["Sydney", "Melbourne"],
    "LB": ["Beirut"],
    "JO": ["Amman"],
    "SO": ["Mogadishu"],
    "SD": ["Khartoum"],
    "LY": ["Tripoli"],
    "CU": ["Havana"],
    "BD": ["Dhaka"],
    "NP": ["Kathmandu"],
    "CL": ["Santiago"],
}


def _street_sim(street1: str, street2: str) -> float:
    """Compute street similarity after normalization. Returns 0.0 if either is empty."""
    s1 = _nt(street1) if street1 else ""
    s2 = _nt(street2) if street2 else ""
    if not s1 or not s2:
        return 0.0
    return compute_address_similarity(s1, s2)


def _postal_match(p1: str, p2: str) -> float:
    """Returns 1.0 if both non-empty and match after normalization."""
    c1 = _nt(p1 or "").replace(" ", "").upper()
    c2 = _nt(p2 or "").replace(" ", "").upper()
    return 1.0 if (c1 and c2 and c1 == c2) else 0.0


def _pick_name(region: str) -> str:
    pools = {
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
    pool = pools.get(region, NAMES_SOUTH_ASIA)
    return random.choice(pool)


def _pick_city(country: str) -> str:
    return random.choice(CITIES.get(country, ["Unknown"]))


def generate_dataset(n_samples: int = 1200, seed: int = 42):
    """Generate synthetic OWS alerts and compute all features."""
    random.seed(seed)

    geocoder = Geocoder()
    rule_engine = GeoRuleEngine()
    migration = MigrationLookup()

    all_countries = list(CITIES.keys())
    # Countries with CTRP locations
    ctrp_countries = ["AF", "SY", "IR", "IQ", "KP", "LY", "SO", "SD", "CU"]
    non_ctrp_countries = [c for c in all_countries if c not in ctrp_countries]

    records = []
    alert_id = 1000

    # --- TRUE MATCHES (~20%) ---
    n_true = int(n_samples * 0.20)

    # Scenario: Same city same country (strongest match)
    for _ in range(n_true // 3):
        country = random.choice(all_countries)
        city = _pick_city(country)
        coord = geocoder.geocode(city, country)
        if not coord:
            continue
        name = _pick_name(coord.region)
        records.append(_make_record(
            alert_id, name, city, country, name, city, country,
            dob_match=1, geocoder=geocoder, rule_engine=rule_engine,
            migration=migration, label=1,
        ))
        alert_id += 1

    # Scenario: Same country, nearby cities
    for _ in range(n_true // 3):
        country = random.choice([c for c in all_countries if len(CITIES.get(c, [])) >= 2])
        cities = random.sample(CITIES[country], 2)
        coord = geocoder.geocode(cities[0], country)
        if not coord:
            continue
        name = _pick_name(coord.region)
        records.append(_make_record(
            alert_id, name, cities[0], country, name, cities[1], country,
            dob_match=1, geocoder=geocoder, rule_engine=rule_engine,
            migration=migration, label=1,
        ))
        alert_id += 1

    # Scenario: Metro cluster and border-city true matches
    metro_pairs = [
        ("Dubai", "AE", "Sharjah", "AE"),
        ("San Francisco", "US", "Oakland", "US"),
        ("Delhi", "IN", "Delhi", "IN"),
        ("Strasbourg", "FR", "Kehl", "DE"),       # border city — 4.7 km apart
        ("Strasbourg", "FR", "Kehl", "DE"),       # extra weight for border cases
    ]
    for _ in range(n_true // 6):
        pair = random.choice(metro_pairs)
        coord = geocoder.geocode(pair[0], pair[1])
        if not coord:
            continue
        name = _pick_name(coord.region)
        records.append(_make_record(
            alert_id, name, pair[0], pair[1], name, pair[2], pair[3],
            dob_match=1, geocoder=geocoder, rule_engine=rule_engine,
            migration=migration, label=1,
        ))
        alert_id += 1

    # Scenario: Diaspora corridor true matches
    # NOTE: Only same-country or very short-distance diaspora pairs qualify as true matches.
    # Cross-continent pairs (Berlin-Damascus, Stockholm-Mogadishu) are NOT true matches
    # even with high diaspora probability — those are FPs with plausible migration.
    diaspora_pairs = [
        ("London", "GB", "Birmingham", "GB"),
        ("Istanbul", "TR", "Ankara", "TR"),
        ("Toronto", "CA", "Vancouver", "CA"),
        ("Sao Paulo", "BR", "Rio de Janeiro", "BR"),
        ("Mumbai", "IN", "Delhi", "IN"),
    ]
    for _ in range(max(0, n_true - len(records))):
        pair = random.choice(diaspora_pairs)
        coord = geocoder.geocode(pair[0], pair[1])
        if not coord:
            continue
        name = _pick_name(coord.region if coord else "South Asia")
        records.append(_make_record(
            alert_id, name, pair[0], pair[1], name, pair[2], pair[3],
            dob_match=1, geocoder=geocoder, rule_engine=rule_engine,
            migration=migration, label=1,
        ))
        alert_id += 1

    # --- FALSE POSITIVES (~80%) ---
    n_fp = n_samples - len(records)

    # Scenario: Cross-border, different continents
    for _ in range(n_fp // 4):
        c1, c2 = random.sample(all_countries, 2)
        city1 = _pick_city(c1)
        city2 = _pick_city(c2)
        coord1 = geocoder.geocode(city1, c1)
        if not coord1:
            continue
        name = _pick_name(coord1.region)
        records.append(_make_record(
            alert_id, name, city1, c1, name, city2, c2,
            dob_match=random.choice([0, 1]), geocoder=geocoder,
            rule_engine=rule_engine, migration=migration, label=0,
        ))
        alert_id += 1

    # Scenario: Common name, different regions
    for _ in range(n_fp // 4):
        c1 = random.choice(non_ctrp_countries)
        c2 = random.choice(ctrp_countries)
        city1 = _pick_city(c1)
        city2 = _pick_city(c2)
        coord1 = geocoder.geocode(city1, c1)
        if not coord1:
            continue
        name = random.choice(NAMES_SOUTH_ASIA)  # common names
        records.append(_make_record(
            alert_id, name, city1, c1, name, city2, c2,
            dob_match=1, geocoder=geocoder, rule_engine=rule_engine,
            migration=migration, label=0,
        ))
        alert_id += 1

    # Scenario: Same name in different cities, same continent
    for _ in range(n_fp // 6):
        region_countries = {
            "europe": ["DE", "GB", "FR", "US", "TR", "NL", "SE"],
            "asia": ["IN", "PK", "BD", "NP", "CN", "JP"],
            "mideast": ["SA", "AE", "IQ", "JO", "LB"],
        }
        region = random.choice(list(region_countries.keys()))
        c1, c2 = random.sample(region_countries[region], 2)
        city1 = _pick_city(c1)
        city2 = _pick_city(c2)
        coord1 = geocoder.geocode(city1, c1)
        if not coord1:
            continue
        name = _pick_name(coord1.region)
        records.append(_make_record(
            alert_id, name, city1, c1, name, city2, c2,
            dob_match=random.choice([0, 0, 1]), geocoder=geocoder,
            rule_engine=rule_engine, migration=migration, label=0,
        ))
        alert_id += 1

    # Scenario: Common city name FP (Birmingham UK vs Birmingham US)
    common_city_pairs = [
        ("Birmingham", "GB", "Birmingham", "US"),
        ("Springfield", "US", "Springfield", "US"),
        ("Santiago", "CL", "Santiago", "CL"),
    ]
    for _ in range(min(30, n_fp // 10)):
        pair = random.choice(common_city_pairs)
        name = random.choice(NAMES_EUROPE + NAMES_AMERICAS)
        records.append(_make_record(
            alert_id, name, pair[0], pair[1], name, pair[2], pair[3],
            dob_match=1, geocoder=geocoder, rule_engine=rule_engine,
            migration=migration, label=0,
        ))
        alert_id += 1

    # Scenario: CTRP location FPs
    for _ in range(n_fp // 8):
        c_cust = random.choice(non_ctrp_countries)
        c_watch = random.choice(ctrp_countries)
        city1 = _pick_city(c_cust)
        city2 = _pick_city(c_watch)
        coord = geocoder.geocode(city1, c_cust)
        if not coord:
            continue
        name = random.choice(NAMES_SOUTH_ASIA + NAMES_MIDDLE_EAST)
        records.append(_make_record(
            alert_id, name, city1, c_cust, name, city2, c_watch,
            dob_match=1, geocoder=geocoder, rule_engine=rule_engine,
            migration=migration, label=0,
        ))
        alert_id += 1

    # Fill remaining FPs with random cross-border
    while len(records) < n_samples:
        c1, c2 = random.sample(all_countries, 2)
        city1 = _pick_city(c1)
        city2 = _pick_city(c2)
        coord1 = geocoder.geocode(city1, c1)
        if not coord1:
            continue
        name = _pick_name(coord1.region)
        records.append(_make_record(
            alert_id, name, city1, c1, name, city2, c2,
            dob_match=random.choice([0, 1]), geocoder=geocoder,
            rule_engine=rule_engine, migration=migration, label=0,
        ))
        alert_id += 1

    # --- OBFUSCATED TRUE MATCHES (~additional 200 samples) ---
    # These are the same true matches as above but with city/name inputs that
    # have been deliberately obfuscated.  After normalize_text() is applied
    # by compute_address_similarity() and name_similarity() the features will
    # resolve to the same values as a clean true match (label=1).
    #
    # We pass the OBFUSCATED string as cust_city so the address_similarity
    # feature is computed from obfuscated vs canonical — exactly what happens
    # at runtime when a screener types "L i s b o n" into the customer record.

    def _inter_char(s: str) -> str:
        """Insert a space between every character: 'salem' → 's a l e m'."""
        return " ".join(s)

    def _diacritic_add(city: str, country: str) -> tuple[str, str]:
        """Return a diacritic/locale variant of the city if one is known."""
        _variants = {
            ("Munich", "DE"): ("München", "DE"),
            ("Cologne", "DE"): ("Köln", "DE"),
            ("Zurich", "CH"): ("Zürich", "CH"),
            ("Lisbon", "PT"): ("Lisboa", "PT"),
            ("Moscow", "RU"): ("Moskva", "RU"),
            ("Copenhagen", "DK"): ("København", "DK"),
            ("Brussels", "BE"): ("Bruxelles", "BE"),
            ("Geneva", "CH"): ("Genève", "CH"),
            ("Vienna", "AT"): ("Wien", "AT"),
            ("Prague", "CZ"): ("Praha", "CZ"),
        }
        return _variants.get((city, country), (city, country))

    # Obfuscation scenario 1: inter-character spaces on city name
    obf_city_pairs = [
        ("Lisbon", "PT"), ("Tehran", "IR"), ("Riyadh", "SA"),
        ("Kabul", "AF"), ("Damascus", "SY"), ("Baghdad", "IQ"),
        ("Mumbai", "IN"), ("Beijing", "CN"), ("Moscow", "RU"),
        ("London", "GB"), ("Berlin", "DE"), ("Cairo", "EG"),
    ]
    for _ in range(80):
        pair = random.choice(obf_city_pairs)
        clean_city, country = pair
        obf_city = _inter_char(clean_city.lower())  # "L i s b o n"
        coord = geocoder.geocode(clean_city, country)
        if not coord:
            continue
        name = _pick_name(coord.region)
        records.append(_make_record(
            alert_id, name, obf_city, country, name, clean_city, country,
            dob_match=1, geocoder=geocoder, rule_engine=rule_engine,
            migration=migration, label=1,
        ))
        alert_id += 1

    # Obfuscation scenario 2: diacritic / locale name variants
    for _ in range(50):
        base_pair = random.choice(list(_diacritic_add.__closure__[0].cell_contents.keys())
                                  if False else [
            ("Munich", "DE"), ("Lisbon", "PT"), ("Zurich", "CH"),
            ("Cologne", "DE"), ("Moscow", "RU"), ("Vienna", "AT"),
        ])
        clean_city, country = base_pair
        obf_city, _ = _diacritic_add(clean_city, country)
        coord = geocoder.geocode(clean_city, country)
        if not coord:
            continue
        name = _pick_name(coord.region)
        records.append(_make_record(
            alert_id, name, obf_city, country, name, clean_city, country,
            dob_match=1, geocoder=geocoder, rule_engine=rule_engine,
            migration=migration, label=1,
        ))
        alert_id += 1

    # Obfuscation scenario 3: historical city aliases (customer uses old name)
    historical_pairs = [
        ("Madras", "IN", "Chennai", "IN"),
        ("Bombay", "IN", "Mumbai", "IN"),
        ("Calcutta", "IN", "Kolkata", "IN"),
        ("Rangoon", "MM", "Yangon", "MM"),
        ("Dacca", "BD", "Dhaka", "BD"),
        ("Peking", "CN", "Beijing", "CN"),
        ("Saigon", "VN", "Ho Chi Minh City", "VN"),
        ("Jiddah", "SA", "Jeddah", "SA"),
        ("Teheran", "IR", "Tehran", "IR"),
    ]
    for _ in range(50):
        pair = random.choice(historical_pairs)
        obf_city, obf_country, clean_city, clean_country = pair
        coord = geocoder.geocode(clean_city, clean_country)
        if not coord:
            continue
        name = _pick_name(coord.region)
        records.append(_make_record(
            alert_id, name, obf_city, obf_country, name, clean_city, clean_country,
            dob_match=1, geocoder=geocoder, rule_engine=rule_engine,
            migration=migration, label=1,
        ))
        alert_id += 1

    # Obfuscation scenario 4: phonetic name variants
    # Customer name is a known variant; watchlist has canonical form.
    # The city is the same (same-city true match).
    phonetic_name_pairs = [
        ("Mohammed Al-Rashid", "Muhammad Al-Rashid"),
        ("Aisha Malik", "Ayesha Malik"),
        ("Youssef Ibrahim", "Yusuf Ibrahim"),
        ("Ebrahim Hassan", "Ibrahim Hassan"),
        ("Abdel Rahman", "Abdul Rahman"),
        ("Mohammed Ali", "Muhammad Ali"),
        ("Fatema Begum", "Fatima Begum"),
        ("Osama Bin Laden", "Usama Bin Laden"),
    ]
    for _ in range(50):
        name_pair = random.choice(phonetic_name_pairs)
        obf_name, clean_name = name_pair
        country = random.choice(["SA", "AE", "IQ", "SY", "AF", "IR", "IN", "PK"])
        city = _pick_city(country)
        coord = geocoder.geocode(city, country)
        if not coord:
            continue
        records.append(_make_record(
            alert_id, obf_name, city, country, clean_name, city, country,
            dob_match=1, geocoder=geocoder, rule_engine=rule_engine,
            migration=migration, label=1,
        ))
        alert_id += 1

    # Obfuscation scenario 5: cardinal number street names (true matches)
    # "11 Ram Street" == "Eleven Ram Street" after normalize_text() cardinal expansion.
    street_true_pairs = [
        ("Mumbai",   "IN", "11 Ram Street",        "Eleven Ram Street",     "400001", "400001"),
        ("Mumbai",   "IN", "1 1  r a m  s t r",   "11 Ram Street",         "4 0 0 0 0 1", "400001"),
        ("Delhi",    "IN", "3 MG Road",             "Three MG Road",         "110001", "110001"),
        ("Kolkata",  "IN", "5 Park Street",         "Five Park Street",      "700016", "700016"),
        ("London",   "GB", "12 Baker Street",       "Twelve Baker Street",   "W1U6TN", "W1U6TN"),
        ("Berlin",   "DE", "7 Unter den Linden",    "Seven Unter den Linden","10117",  "10117"),
        ("Paris",    "FR", "14 Rue de la Paix",     "Fourteen Rue de la Paix","75001", "75001"),
        ("Dubai",    "AE", "2 Sheikh Zayed Road",   "Two Sheikh Zayed Road", "",       ""),
        ("New York", "US", "9 West 42nd",           "Nine West 42nd",        "10036",  "10036"),
        ("Toronto",  "CA", "20 Bay Street",         "Twenty Bay Street",     "M5J2N8", "M5J2N8"),
    ]
    for _ in range(60):
        entry = random.choice(street_true_pairs)
        city, country, cust_street, watch_street, cust_postal, watch_postal = entry
        coord = geocoder.geocode(city, country)
        if not coord:
            continue
        name = _pick_name(coord.region)
        records.append(_make_record(
            alert_id, name, city, country, name, city, country,
            dob_match=1, geocoder=geocoder, rule_engine=rule_engine,
            migration=migration, label=1,
            cust_street=cust_street, watch_street=watch_street,
            cust_postal=cust_postal, watch_postal=watch_postal,
        ))
        alert_id += 1

    # Obfuscation scenario 6: different streets — true FPs (same city, different street, label=0)
    # These ensure the model learns that street mismatch reduces match confidence.
    street_fp_pairs = [
        ("Mumbai",  "IN", "11 Ram Street",   "22 Church Road",    "400001", "400002"),
        ("Delhi",   "IN", "5 Park Avenue",   "17 Gandhi Nagar",   "110001", "110085"),
        ("London",  "GB", "12 Baker Street", "45 Oxford Street",  "W1U6TN", "W1D1BS"),
        ("Kolkata", "IN", "88 Commercial Rd","3 Gariahat Road",   "700073", "700019"),
    ]
    for _ in range(30):
        entry = random.choice(street_fp_pairs)
        city, country, cust_street, watch_street, cust_postal, watch_postal = entry
        coord = geocoder.geocode(city, country)
        if not coord:
            continue
        name = _pick_name(coord.region)
        records.append(_make_record(
            alert_id, name, city, country, name, city, country,
            dob_match=1, geocoder=geocoder, rule_engine=rule_engine,
            migration=migration, label=0,
            cust_street=cust_street, watch_street=watch_street,
            cust_postal=cust_postal, watch_postal=watch_postal,
        ))
        alert_id += 1

    random.shuffle(records)
    return records


def _make_record(
    alert_id, name, cust_city, cust_country, watch_name, watch_city, watch_country,
    dob_match, geocoder, rule_engine, migration, label,
    cust_street: str = "", watch_street: str = "",
    cust_postal: str = "", watch_postal: str = "",
):
    """Build a complete record with all computed features."""
    # Normalise
    cust_norm = normalise_address(cust_city, cust_country)
    watch_norm = normalise_address(watch_city, watch_country)

    # Geocode
    cust_coord = geocoder.geocode(cust_norm.city, cust_norm.country_iso)
    watch_coord = geocoder.geocode(watch_norm.city, watch_norm.country_iso)

    if not cust_coord or not watch_coord:
        # Fallback: large distance, no match
        return {
            "alert_id": f"GEO-{alert_id:06d}",
            "customer_name": name, "customer_city": cust_city,
            "customer_country": cust_country,
            "watchlist_name": watch_name, "watchlist_city": watch_city,
            "watchlist_country": watch_country,
            "dob_match": dob_match,
            "distance_km": 10000, "distance_norm": 1.0,
            "country_match": 0, "city_match": 0, "region_match": 0,
            "diaspora_probability": 0.01, "ctrp_triggered": 0,
            "historical_fp_similarity": 0.5, "address_similarity": 0.05,
            "border_proximity": 0, "metro_cluster_match": 0,
            "street_similarity": 0.0, "postal_match": 0.0,
            "city_pair_key": "::".join(sorted([f"{cust_city.lower()}|{cust_country}", f"{watch_city.lower()}|{watch_country}"])),
            "label": label,
        }

    # Distance
    dist = compute_distance(cust_coord.lat, cust_coord.lon, watch_coord.lat, watch_coord.lon)

    # Diaspora
    diaspora_prob = migration.get_diaspora_probability(
        watch_norm.country_iso, cust_norm.country_iso
    )

    # Rules
    signals = rule_engine.evaluate(
        customer_city=cust_norm.city,
        customer_country=cust_norm.country_iso,
        customer_region=cust_coord.region,
        watchlist_city=watch_norm.city,
        watchlist_country=watch_norm.country_iso,
        watchlist_region=watch_coord.region,
        distance_km=dist.distance_km,
        customer_population=cust_coord.population,
        diaspora_probability=diaspora_prob,
        address_suppression=cust_norm.suppression_flag,
    )

    # Address similarity (full: street + city + country + postal)
    addr_sim = compute_address_similarity(
        _nt(" ".join(p for p in [cust_street, cust_city, cust_country, cust_postal] if p)),
        _nt(" ".join(p for p in [watch_street, watch_city, watch_country, watch_postal] if p)),
    )

    # Street similarity (feature 11)
    street_sim = _street_sim(cust_street, watch_street)

    # Postal match (feature 12)
    post_match = _postal_match(cust_postal, watch_postal)

    # Historical FP similarity placeholder (will be computed after memory is built)
    hist_fp = random.uniform(0.3, 0.9) if label == 0 else random.uniform(0.1, 0.5)

    city_pair_key = "::".join(sorted([
        f"{cust_norm.city.lower()}|{cust_norm.country_iso}",
        f"{watch_norm.city.lower()}|{watch_norm.country_iso}",
    ]))

    return {
        "alert_id": f"GEO-{alert_id:06d}",
        "customer_name": name, "customer_city": cust_city,
        "customer_country": cust_country,
        "watchlist_name": watch_name, "watchlist_city": watch_city,
        "watchlist_country": watch_country,
        "dob_match": dob_match,
        "distance_km": dist.distance_km,
        "distance_norm": round(dist.distance_norm, 4),
        "country_match": signals.country_match,
        "city_match": signals.city_match,
        "region_match": signals.region_match,
        "diaspora_probability": round(diaspora_prob, 4),
        "ctrp_triggered": signals.ctrp_triggered,
        "historical_fp_similarity": round(hist_fp, 4),
        "address_similarity": round(addr_sim, 4),
        "border_proximity": signals.border_proximity,
        "metro_cluster_match": signals.metro_cluster_match,
        "street_similarity": round(street_sim, 4),
        "postal_match": post_match,
        "city_pair_key": city_pair_key,
        "label": label,
    }


def save_dataset(records: list[dict], filename: str = "synthetic_ows_alerts.csv"):
    """Save records to CSV."""
    filepath = os.path.join(DATA_DIR, filename)
    if not records:
        print("No records to save.")
        return

    fieldnames = list(records[0].keys())
    with open(filepath, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)

    # Also save a historical cases subset for the memory store
    historical = [r for r in records[:int(len(records) * 0.7)]]
    hist_path = os.path.join(DATA_DIR, "historical_cases.csv")
    with open(hist_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(historical)

    # Count stats
    n_fp = sum(1 for r in records if r["label"] == 0)
    n_tp = sum(1 for r in records if r["label"] == 1)
    print(f"Dataset saved: {filepath}")
    print(f"  Total records: {len(records)}")
    print(f"  False positives: {n_fp} ({n_fp/len(records):.1%})")
    print(f"  True matches: {n_tp} ({n_tp/len(records):.1%})")
    print(f"  Historical cases: {len(historical)} (saved to {hist_path})")


if __name__ == "__main__":
    print("Generating synthetic OWS alert dataset...")
    records = generate_dataset(n_samples=1200, seed=42)
    save_dataset(records)
    print("Done.")
