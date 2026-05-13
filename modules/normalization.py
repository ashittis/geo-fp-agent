"""
Address Normalisation Module (N-02)

Three-stage pipeline:
  1. Lexical cleaning — lowercase, strip punctuation, expand abbreviations
  2. Country standardisation — resolve to ISO 3166-1 alpha-2
  3. City name resolution — canonical English names via lookup
"""

import re
from dataclasses import dataclass

# Stage 1: Abbreviation expansion dictionary
ABBREVIATIONS = {
    # Street types — English
    "st.": "street", "st": "street",
    "rd.": "road", "rd": "road",
    "ave.": "avenue", "ave": "avenue", "av": "avenue",
    "blvd.": "boulevard", "blvd": "boulevard",
    "apt.": "apartment", "apt": "apartment",
    "dr.": "drive", "dr": "drive",
    "ln.": "lane", "ln": "lane",
    "ct.": "court", "ct": "court",
    "pl.": "place", "pl": "place",
    "hwy": "highway", "hwy.": "highway",
    "pkwy": "parkway", "pkwy.": "parkway",
    "cir": "circle", "cir.": "circle",
    "sq": "square", "sq.": "square",
    "bldg": "building", "bldg.": "building",
    "flr": "floor", "flr.": "floor",
    # Directions
    "w.": "west", "w": "west",
    "e.": "east", "e": "east",
    "n.": "north", "n": "north",
    "s.": "south", "s": "south",
    "nw": "northwest", "ne": "northeast",
    "sw": "southwest", "se": "southeast",
    # South Asian street types
    "ngr": "nagar",
    "mg": "marg",
    "col": "colony",
    "mkt": "market",
    "cmpd": "compound",
    "extn": "extension",
    "encl": "enclave",
    "sec": "sector",
    "soc": "society",
    "chowk": "chowk",
    "gali": "gali",
    # Middle Eastern / Arabic street types
    "rua": "street",    # Portuguese (Lisbon)
    "str": "street",    # German/Eastern European
    "strasse": "street",
    "straße": "street",
    "calle": "street",  # Spanish
    "rue": "street",    # French
    "via": "street",    # Italian
    "sharia": "street", # Arabic
    "tariq": "road",    # Arabic (road — note: also a name, context-dependent)
}

# Stage 2: Country name -> ISO 3166-1 alpha-2
COUNTRY_MAP = {
    # Full names
    "afghanistan": "AF", "albania": "AL", "algeria": "DZ", "argentina": "AR",
    "australia": "AU", "austria": "AT", "azerbaijan": "AZ",
    "bahrain": "BH", "bangladesh": "BD", "belarus": "BY", "belgium": "BE",
    "bolivia": "BO", "bosnia": "BA", "brazil": "BR", "brunei": "BN",
    "bulgaria": "BG", "cambodia": "KH", "cameroon": "CM", "canada": "CA",
    "chile": "CL", "china": "CN", "colombia": "CO", "costa rica": "CR",
    "croatia": "HR", "cuba": "CU", "czech republic": "CZ", "czechia": "CZ",
    "denmark": "DK", "ecuador": "EC", "egypt": "EG", "ethiopia": "ET",
    "finland": "FI", "france": "FR", "germany": "DE", "ghana": "GH",
    "greece": "GR", "guatemala": "GT", "guyana": "GY",
    "honduras": "HN", "hungary": "HU", "iceland": "IS", "india": "IN",
    "indonesia": "ID", "iran": "IR", "iraq": "IQ", "ireland": "IE",
    "israel": "IL", "italy": "IT", "jamaica": "JM", "japan": "JP",
    "jordan": "JO", "kazakhstan": "KZ", "kenya": "KE",
    "korea": "KR", "south korea": "KR", "north korea": "KP",
    "kuwait": "KW", "kyrgyzstan": "KG", "laos": "LA", "latvia": "LV",
    "lebanon": "LB", "libya": "LY", "lithuania": "LT", "luxembourg": "LU",
    "malaysia": "MY", "mexico": "MX", "mongolia": "MN", "morocco": "MA",
    "mozambique": "MZ", "myanmar": "MM", "nepal": "NP", "netherlands": "NL",
    "new zealand": "NZ", "nigeria": "NG", "norway": "NO", "oman": "OM",
    "pakistan": "PK", "palestine": "PS", "panama": "PA", "paraguay": "PY",
    "peru": "PE", "philippines": "PH", "poland": "PL", "portugal": "PT",
    "qatar": "QA", "romania": "RO", "russia": "RU", "saudi arabia": "SA",
    "senegal": "SN", "serbia": "RS", "singapore": "SG", "slovakia": "SK",
    "slovenia": "SI", "somalia": "SO", "south africa": "ZA", "spain": "ES",
    "sri lanka": "LK", "sudan": "SD", "sweden": "SE", "switzerland": "CH",
    "syria": "SY", "taiwan": "TW", "tajikistan": "TJ", "tanzania": "TZ",
    "thailand": "TH", "tunisia": "TN", "turkey": "TR", "turkmenistan": "TM",
    "uganda": "UG", "ukraine": "UA", "united arab emirates": "AE",
    "united kingdom": "GB", "united states": "US", "uruguay": "UY",
    "uzbekistan": "UZ", "venezuela": "VE", "vietnam": "VN", "yemen": "YE",
    "zimbabwe": "ZW",
    # Common variants and abbreviations
    "uk": "GB", "britain": "GB", "great britain": "GB", "england": "GB",
    "scotland": "GB", "wales": "GB",
    "usa": "US", "u.s.a.": "US", "u.s.": "US", "america": "US",
    "uae": "AE", "u.a.e.": "AE", "emirates": "AE",
    "ksa": "SA", "k.s.a.": "SA",
    "dprk": "KP", "rok": "KR",
    "prc": "CN", "p.r.c.": "CN",
    "holland": "NL",
    "burma": "MM",
    "persia": "IR",
    "siam": "TH",
    "ceylon": "LK",
    "zaire": "CD",
    "rhodesia": "ZW",
    # ISO alpha-2 codes map to themselves
    "af": "AF", "al": "AL", "dz": "DZ", "ar": "AR", "au": "AU",
    "at": "AT", "az": "AZ", "bh": "BH", "bd": "BD", "by": "BY",
    "be": "BE", "bo": "BO", "ba": "BA", "br": "BR", "bg": "BG",
    "ca": "CA", "cl": "CL", "cn": "CN", "co": "CO", "cr": "CR",
    "hr": "HR", "cu": "CU", "cz": "CZ", "dk": "DK", "ec": "EC",
    "eg": "EG", "et": "ET", "fi": "FI", "fr": "FR", "de": "DE",
    "gh": "GH", "gr": "GR", "gt": "GT", "gy": "GY", "hn": "HN",
    "hu": "HU", "is": "IS", "in": "IN", "id": "ID", "ir": "IR",
    "iq": "IQ", "ie": "IE", "il": "IL", "it": "IT", "jm": "JM",
    "jp": "JP", "jo": "JO", "kz": "KZ", "ke": "KE", "kr": "KR",
    "kp": "KP", "kw": "KW", "kg": "KG", "la": "LA", "lv": "LV",
    "lb": "LB", "ly": "LY", "lt": "LT", "lu": "LU", "my": "MY",
    "mx": "MX", "mn": "MN", "ma": "MA", "mz": "MZ", "mm": "MM",
    "np": "NP", "nl": "NL", "nz": "NZ", "ng": "NG", "no": "NO",
    "om": "OM", "pk": "PK", "ps": "PS", "pa": "PA", "py": "PY",
    "pe": "PE", "ph": "PH", "pl": "PL", "pt": "PT", "qa": "QA",
    "ro": "RO", "ru": "RU", "sa": "SA", "sn": "SN", "rs": "RS",
    "sg": "SG", "sk": "SK", "si": "SI", "so": "SO", "za": "ZA",
    "es": "ES", "lk": "LK", "sd": "SD", "se": "SE", "ch": "CH",
    "sy": "SY", "tw": "TW", "tj": "TJ", "tz": "TZ", "th": "TH",
    "tn": "TN", "tr": "TR", "tm": "TM", "ug": "UG", "ua": "UA",
    "ae": "AE", "gb": "GB", "us": "US", "uy": "UY", "uz": "UZ",
    "ve": "VE", "vn": "VN", "ye": "YE", "zw": "ZW",
    # ISO alpha-3
    "afg": "AF", "gbr": "GB", "usa": "US", "are": "AE", "ind": "IN",
    "pak": "PK", "irq": "IQ", "irn": "IR", "syr": "SY", "deu": "DE",
    "fra": "FR", "tur": "TR", "sau": "SA", "egy": "EG", "nga": "NG",
    "bra": "BR", "chn": "CN", "jpn": "JP", "kor": "KR", "prk": "KP",
    "rus": "RU", "ukr": "UA", "can": "CA", "aus": "AU", "mex": "MX",
    "nld": "NL", "bel": "BE", "che": "CH", "aut": "AT", "swe": "SE",
    "nor": "NO", "dnk": "DK", "fin": "FI", "isl": "IS", "pol": "PL",
    "cze": "CZ", "hun": "HU", "rou": "RO", "bgr": "BG", "lbn": "LB",
    "jor": "JO", "kwt": "KW", "qat": "QA", "omn": "OM", "yem": "YE",
    "lby": "LY", "tun": "TN", "mar": "MA", "dza": "DZ", "som": "SO",
    "sdn": "SD", "eth": "ET", "ken": "KE", "zaf": "ZA", "bgd": "BD",
    "lka": "LK", "npl": "NP", "idn": "ID", "tha": "TH", "vnm": "VN",
    "phl": "PH", "sgp": "SG", "mys": "MY", "cub": "CU", "col": "CO",
    "per": "PE", "chl": "CL", "arg": "AR", "grc": "GR",
}

# Stage 3: City name resolution — historical/variant names to canonical
CITY_ALIASES = {
    # ── South Asia ────────────────────────────────────────────────────────────
    "bombay": "Mumbai", "mumbay": "Mumbai",
    "calcutta": "Kolkata", "kolcata": "Kolkata",
    "madras": "Chennai",
    "bangalore": "Bengaluru",
    "benares": "Varanasi", "banaras": "Varanasi", "kashi": "Varanasi",
    "baroda": "Vadodara",
    "poona": "Pune",
    "allahabad": "Prayagraj",
    "dacca": "Dhaka", "daka": "Dhaka",
    "dilli": "Delhi", "new delhi": "Delhi",
    "islamabad": "Islamabad",

    # ── East Asia ─────────────────────────────────────────────────────────────
    "peking": "Beijing", "peiping": "Beijing",
    "canton": "Guangzhou",
    "nanking": "Nanjing", "nankin": "Nanjing",
    "mukden": "Shenyang",
    "port arthur": "Dalian",
    "formosa": "Taipei",
    "edo": "Tokyo",
    "chosen": "Seoul",

    # ── Southeast Asia ────────────────────────────────────────────────────────
    "saigon": "Ho Chi Minh City",
    "rangoon": "Yangon", "rangun": "Yangon",
    "batavia": "Jakarta",
    "siam": "Bangkok",
    "phnom penh": "Phnom Penh",

    # ── Middle East / Arabian Peninsula ──────────────────────────────────────
    "jiddah": "Jeddah", "jedda": "Jeddah", "jidda": "Jeddah",
    "riyad": "Riyadh", "riad": "Riyadh",
    "cabul": "Kabul", "qabul": "Kabul",
    "teheran": "Tehran", "tehran": "Tehran",
    "bagdad": "Baghdad", "baghdad": "Baghdad",
    "mosul": "Mosul", "mawsil": "Mosul",
    "basra": "Basra", "basrah": "Basra", "busra": "Basra",
    "aleppo": "Aleppo", "haleb": "Aleppo", "halab": "Aleppo",
    "antioch": "Antakya",
    "smyrna": "Izmir",
    "adrianople": "Edirne",
    "beyrouth": "Beirut", "bayrut": "Beirut",
    "amman": "Amman", "ammann": "Amman",
    "aden": "Aden",
    "muscat": "Muscat", "masqat": "Muscat",

    # ── Central Asia ──────────────────────────────────────────────────────────
    "tashkend": "Tashkent",
    "samarkand": "Samarkand", "samarqand": "Samarkand",
    "bukhara": "Bukhara", "buxoro": "Bukhara",
    "alma ata": "Almaty", "alma-ata": "Almaty",
    "frunze": "Bishkek",
    "ashkhabad": "Ashgabat",

    # ── Africa ────────────────────────────────────────────────────────────────
    "salisbury": "Harare",
    "lourenco marques": "Maputo",
    "leopoldville": "Kinshasa",
    "stanleyville": "Kisangani",
    "elizabethville": "Lubumbashi",
    "fort lamy": "N'Djamena",
    "dahomey": "Cotonou",
    "abidjan": "Abidjan",
    "bathurst": "Banjul",
    "dakar": "Dakar",

    # ── Eastern Europe ────────────────────────────────────────────────────────
    "leningrad": "Saint Petersburg", "petrograd": "Saint Petersburg",
    "stalingrad": "Volgograd",
    "königsberg": "Kaliningrad", "konigsberg": "Kaliningrad",
    "danzig": "Gdansk",
    "breslau": "Wroclaw",
    "stettin": "Szczecin",
    "pressburg": "Bratislava",
    "lemberg": "Lviv", "lwow": "Lviv",
    "czernowitz": "Chernivtsi",
    "konstantinopel": "Istanbul", "byzantium": "Istanbul",
    "constantinople": "Istanbul",

    # ── Western Europe ────────────────────────────────────────────────────────
    "koln": "Cologne", "köln": "Cologne",
    "moskva": "Moscow", "moskow": "Moscow",
    "roma": "Rome",
    "wien": "Vienna",
    "praha": "Prague",
    "warszawa": "Warsaw",
    "bucuresti": "Bucharest",
    "kobenhavn": "Copenhagen", "kobenhaven": "Copenhagen",
    "lissabon": "Lisbon", "lisboa": "Lisbon",
    "munchen": "Munich", "münchen": "Munich", "muenchen": "Munich",
    "zurich": "Zurich", "zürich": "Zurich", "zuerich": "Zurich",
    "geneve": "Geneva", "genf": "Geneva",
    "bale": "Basel", "basel": "Basel",
    "bruxelles": "Brussels", "brussel": "Brussels",
    "den haag": "The Hague", "s-gravenhage": "The Hague",
    "aix la chapelle": "Aachen",
    "nuremberg": "Nuremberg", "nurnberg": "Nuremberg", "nürnberg": "Nuremberg",
    "helsingfors": "Helsinki",
    "christiania": "Oslo",
    "gothenburg": "Gothenburg", "goteborg": "Gothenburg", "göteborg": "Gothenburg",

    # ── Americas ──────────────────────────────────────────────────────────────
    "new amsterdam": "New York",
    "saint domingue": "Port-au-Prince",

    # ── Spelling / transliteration variants already in base but re-affirmed ───
    "mumbai": "Mumbai",
    "kolkata": "Kolkata",
    "chennai": "Chennai",
    "bengaluru": "Bengaluru",
    "beijing": "Beijing",
    "yangon": "Yangon",
    "jakarta": "Jakarta",
    "istanbul": "Istanbul",
    "volgograd": "Volgograd",
    "gdansk": "Gdansk",
    "wroclaw": "Wroclaw",
    "lviv": "Lviv",
    "bratislava": "Bratislava",
    "edinburgh": "Edinburgh",
}

# City names commonly used as street names (token suppression targets)
CITY_NAME_STREETS = {
    "havana", "tehran", "cuba", "damascus", "berlin", "paris",
    "london", "cairo", "moscow", "baghdad", "lima", "sydney",
    "tokyo", "nairobi", "tripoli", "kabul", "ankara", "istanbul",
}


@dataclass
class NormalisedAddress:
    """Structured output of the normalisation pipeline."""
    city: str
    country_iso: str
    raw_input: str
    street_tokens: list
    suppression_flag: bool = False


def _lexical_clean(text: str) -> str:
    """Stage 1: Lowercase, strip punctuation, expand abbreviations."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s,.-]", "", text)
    tokens = text.split()
    expanded = []
    for t in tokens:
        clean = t.strip(".,;:-")
        expanded.append(ABBREVIATIONS.get(clean, clean))
    return " ".join(expanded)


def _resolve_country(country_raw: str) -> str:
    """Stage 2: Resolve country to ISO 3166-1 alpha-2."""
    key = country_raw.lower().strip().strip(".,;:-")
    iso = COUNTRY_MAP.get(key)
    if iso:
        return iso
    # Try without periods
    key_no_dots = key.replace(".", "")
    iso = COUNTRY_MAP.get(key_no_dots)
    if iso:
        return iso
    # Return uppercase of input as fallback
    return country_raw.upper()[:2]


def _resolve_city(city_raw: str) -> str:
    """Stage 3: Resolve city to canonical English name.

    Applies normalize_text() first so obfuscated inputs like 'S t r a s b o u r g'
    are collapsed before alias lookup and title-casing.
    """
    from utils.string_similarity import normalize_text as _nt
    normalised = _nt(city_raw)
    key = normalised.lower().strip().strip(".,;:-")
    canonical = CITY_ALIASES.get(key)
    if canonical:
        return canonical
    # Title-case the normalised form as fallback
    return normalised.strip().title()


def _detect_street_suppression(address_text: str, resolved_city: str) -> tuple[bool, list]:
    """
    Detect if a city name appears in the street field rather than the city field.
    Returns (suppression_flag, street_tokens).
    """
    text_lower = address_text.lower()
    street_tokens = []
    suppression = False

    street_indicators = ["street", "road", "avenue", "boulevard", "drive", "lane"]
    for city_name in CITY_NAME_STREETS:
        if city_name in text_lower:
            # Check if it's followed by a street indicator
            for indicator in street_indicators:
                pattern = rf"\b{re.escape(city_name)}\s+{indicator}\b"
                if re.search(pattern, text_lower):
                    suppression = True
                    street_tokens.append(f"{city_name} {indicator}")
                    break

    return suppression, street_tokens


def normalise_address(city: str, country: str, full_address: str = "") -> NormalisedAddress:
    """
    Run the full 3-stage normalisation pipeline on an address.

    Args:
        city: Raw city name
        country: Raw country name or code
        full_address: Optional full address string for suppression detection

    Returns:
        NormalisedAddress with canonical city, ISO country, and suppression flags
    """
    # If no full address provided, construct from parts
    if not full_address:
        full_address = f"{city}, {country}"

    cleaned = _lexical_clean(full_address)
    country_iso = _resolve_country(country)
    resolved_city = _resolve_city(city)
    suppression, street_tokens = _detect_street_suppression(cleaned, resolved_city)

    return NormalisedAddress(
        city=resolved_city,
        country_iso=country_iso,
        raw_input=full_address,
        street_tokens=street_tokens,
        suppression_flag=suppression,
    )
