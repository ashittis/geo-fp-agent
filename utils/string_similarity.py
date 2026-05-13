"""
Shared string similarity utilities.

Extracted from modules/feature_builder.py and ows/rules.py to avoid duplication.
Used by the OWS name matching (ows/rules.py) and the GEO feature builder (N-06).
"""

import re
import unicodedata
from collections import Counter


# ---------------------------------------------------------------------------
# Normalisation helpers
# ---------------------------------------------------------------------------

def _collapse_inter_char_spaces(s: str) -> str:
    """
    Collapse inter-character spacing within each word-group.

    Handles:
      "s a l e m"                 → "salem"   (single-space separated)
      "S  A  L  E  M"             → "SALEM"   (double-space separated)
      "L I S B O N"               → "LISBON"
      "T h o m a s   S c h m i d t"  → "thomas schmidt"  (two groups)
      "P T"                       → "PT"

    A "group" is a run of single characters separated by single spaces.
    Groups are separated by two or more spaces (or a word boundary).
    Normal words like "New York" are untouched because their tokens are
    longer than 1 character.
    """
    # Split on 2+ spaces to get candidate word-groups
    groups = re.split(r"  +", s)

    # Special case: if every group produced by the split is itself a single
    # character (e.g. "S  A  L  E  M" → ["S","A","L","E","M"]), the whole
    # string is an inter-char sequence with multi-space separators — collapse
    # all groups into one word.
    if len(groups) >= 2 and all(len(g.strip()) == 1 for g in groups):
        return "".join(g.strip() for g in groups)

    result = []
    for group in groups:
        parts = group.split(" ")
        if len(parts) >= 2 and all(len(p) == 1 for p in parts):
            result.append("".join(parts))
        else:
            result.append(group)
    return " ".join(result)


def normalize_text(s: str) -> str:
    """
    14-step normalization pipeline applied before any similarity computation.

    Steps:
      1  NFKC unicode normalization  (compatibility characters, non-breaking spaces)
      2  Strip zero-width and BOM characters
      3  NFD + strip combining marks  (removes diacritics: ü→u, é→e, ñ→n)
      4  Lowercase
      5  Strip leading/trailing whitespace
      6  Collapse internal whitespace runs → single space
      7  Detect and collapse inter-character spaces  ("s a l e m" → "salem")
      8  Expand apostrophe / compound names  (O'Connor→oconnor, AlHassan→al hassan)
      9  Expand Mc/Mac prefix  (mcdonald→mc donald)
      10 Expand street abbreviations  (st→street, ave→avenue, rd→road …)
      11 Remove geographic noise stopwords  (city, of, the, greater, district …)
      12 Apply canonical name table  (muhammad/mohammed → muhammad)
      13 Apply city alias expansion  (madras→chennai, rangoon→yangon …)
      14 Expand ordinals  (1st→first, 2nd→second, no.→number)
    """
    if not s:
        return s

    # Step 1 — NFKC
    s = unicodedata.normalize("NFKC", s)

    # Step 2 — strip zero-width / BOM / soft-hyphen
    s = re.sub(r"[\u200b\u200c\u200d\u200e\u200f\ufeff\u00ad]", "", s)

    # Step 3a — German umlaut expansion BEFORE diacritic stripping
    # (ü→ue, ö→oe, ä→ae) must happen before NFD strips the combining marks
    _UMLAUT = {"ü": "ue", "ö": "oe", "ä": "ae", "ß": "ss",
               "Ü": "ue", "Ö": "oe", "Ä": "ae"}
    for uml, exp in _UMLAUT.items():
        s = s.replace(uml, exp)

    # Step 3b — NFD → strip combining marks (diacritics: é→e, ñ→n, ç→c …)
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")

    # Step 4 — lowercase
    s = s.lower()

    # Step 5 — strip edges
    s = s.strip()

    # Step 6a — run inter-char collapse BEFORE whitespace collapse so that the
    # multi-space separator ("t h o m a s   s c h m i d t") is still intact
    s = _collapse_inter_char_spaces(s)

    # Step 6b — collapse remaining whitespace runs
    s = re.sub(r"\s+", " ", s)

    # Step 7 — (inter-char already done above)

    # Step 8 — apostrophe fusion: o'connor→oconnor, d'souza→dsouza
    s = re.sub(r"(\w)'(\w)", r"\1\2", s)
    # Single-letter prefix + space: "o connor" → "oconnor", "d souza" → "dsouza"
    # This handles the case where apostrophe was already stripped upstream
    s = re.sub(r"\b([a-z]) ([a-z]{2,})\b", lambda m: m.group(1) + m.group(2)
               if len(m.group(1)) == 1 and m.group(2)[0] in 'bcdfghjklmnpqrstvwxyz'
               else m.group(0), s)
    # CamelCase fusion: AlHassan→al hassan, DelacruzFusion→delacruz fusion
    s = re.sub(r"([a-z])([A-Z])", r"\1 \2", s)

    # Step 9 — Mc/Mac prefix spacing: mcdonald→mc donald, macgregor→mac gregor
    s = re.sub(r"\bmc([a-z])", r"mc \1", s)
    s = re.sub(r"\bmac([a-z])", r"mac \1", s)
    # Step 9.5 — normalise "mc " prefix → "mac " so "mc donald" == "mac donald"
    s = re.sub(r"\bmc ([a-z])", r"mac \1", s)

    # Step 10 — street abbreviation expansion (imported lazily to avoid circular)
    from modules.normalization import ABBREVIATIONS as _ABBR
    tokens = s.split()
    tokens = [_ABBR.get(t, t) for t in tokens]
    s = " ".join(tokens)

    # Step 11 — remove geographic noise stopwords
    import config as _cfg
    tokens = s.split()
    tokens = [t for t in tokens if t not in _cfg.NOISE_STOPWORDS]
    s = " ".join(tokens) if tokens else s

    # Step 12 — canonical name table
    from utils.canonical_names import CANONICAL_NAMES as _CANON
    tokens = s.split()
    tokens = [_CANON.get(t, t) for t in tokens]
    s = " ".join(tokens)

    # Step 13 — city alias expansion
    from modules.normalization import CITY_ALIASES as _CITY
    # Try full string first, then token by token
    if s in _CITY:
        s = _CITY[s].lower()
    else:
        tokens = s.split()
        tokens = [_CITY.get(t, t).lower() for t in tokens]
        s = " ".join(tokens)

    # Step 14 — ordinal expansion
    _ORDINALS = {
        "1st": "first", "2nd": "second", "3rd": "third", "4th": "fourth",
        "5th": "fifth", "6th": "sixth", "7th": "seventh", "8th": "eighth",
        "9th": "ninth", "10th": "tenth", "11th": "eleventh", "12th": "twelfth",
        "no": "number", "no.": "number", "num": "number",
    }
    tokens = s.split()
    tokens = [_ORDINALS.get(t, t) for t in tokens]
    s = " ".join(tokens)

    # Step 14b — cardinal number-to-word expansion (address house numbers)
    _CARDINALS = {
        "1": "one", "2": "two", "3": "three", "4": "four", "5": "five",
        "6": "six", "7": "seven", "8": "eight", "9": "nine", "10": "ten",
        "11": "eleven", "12": "twelve", "13": "thirteen", "14": "fourteen",
        "15": "fifteen", "16": "sixteen", "17": "seventeen", "18": "eighteen",
        "19": "nineteen", "20": "twenty",
    }
    tokens = s.split()
    tokens = [_CARDINALS.get(t, t) for t in tokens]
    s = " ".join(tokens)

    return s.strip()


# ---------------------------------------------------------------------------
# Core utilities
# ---------------------------------------------------------------------------

def tokenize(text: str) -> set[str]:
    """Split text into lowercase word tokens."""
    return set(re.findall(r'\w+', text.lower()))


def levenshtein(s1: str, s2: str) -> int:
    """Compute Levenshtein edit distance between two strings."""
    if len(s1) < len(s2):
        return levenshtein(s2, s1)
    if len(s2) == 0:
        return len(s1)

    prev_row = list(range(len(s2) + 1))
    for i, c1 in enumerate(s1):
        curr_row = [i + 1]
        for j, c2 in enumerate(s2):
            insertions = prev_row[j + 1] + 1
            deletions = curr_row[j] + 1
            substitutions = prev_row[j] + (c1 != c2)
            curr_row.append(min(insertions, deletions, substitutions))
        prev_row = curr_row

    return prev_row[-1]


def name_similarity(name1: str, name2: str) -> float:
    """
    Compute name similarity using token overlap cosine + normalised edit distance.

    Applies normalize_text() to both inputs before scoring so that obfuscated
    variants (inter-char spaces, diacritics, phonetic transliterations, compound
    name fusion, etc.) are resolved to canonical form first.

    Formula: 0.7 * token_cosine + 0.3 * (1 - normalised_levenshtein)
    """
    n1 = normalize_text(name1)
    n2 = normalize_text(name2)

    tokens1 = tokenize(n1)
    tokens2 = tokenize(n2)
    if not tokens1 or not tokens2:
        return 0.0

    all_tokens = tokens1 | tokens2
    vec1 = Counter({t: 1 for t in tokens1})
    vec2 = Counter({t: 1 for t in tokens2})

    dot = sum(vec1[t] * vec2[t] for t in all_tokens)
    mag1 = sum(v ** 2 for v in vec1.values()) ** 0.5
    mag2 = sum(v ** 2 for v in vec2.values()) ** 0.5
    cosine = dot / (mag1 * mag2) if (mag1 * mag2) > 0 else 0.0

    lev = levenshtein(n1, n2)
    max_len = max(len(n1), len(n2), 1)
    norm_lev = lev / max_len

    return 0.7 * cosine + 0.3 * (1.0 - norm_lev)
