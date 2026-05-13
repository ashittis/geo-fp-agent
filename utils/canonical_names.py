"""
Phonetic Name Canonicalization Table

Maps common transliteration variants of Arabic, Persian, and other sanctioned-
name roots to a single canonical form. Applied as Step 12 in normalize_text()
before similarity scoring.

Sources: OFAC SDN list variant spellings, UN Security Council Consolidated List,
EU Consolidated Financial Sanctions List.

Each variant token maps to a canonical token. All keys and values are lowercase.
"""

CANONICAL_NAMES: dict[str, str] = {

    # ── Muhammad ──────────────────────────────────────────────────────────────
    "muhammad":  "muhammad",
    "mohammed":  "muhammad",
    "mohammad":  "muhammad",
    "mohamad":   "muhammad",
    "muhammed":  "muhammad",
    "mehmed":    "muhammad",
    "mehmet":    "muhammad",
    "mahomet":   "muhammad",
    "mahomed":   "muhammad",
    "muhamad":   "muhammad",
    "mohd":      "muhammad",
    "md":        "muhammad",   # South Asian short form

    # ── Ahmad / Ahmed ─────────────────────────────────────────────────────────
    "ahmad":     "ahmad",
    "ahmed":     "ahmad",
    "ahmet":     "ahmad",
    "achmed":    "ahmad",

    # ── Abdul / Abdel / Abd ───────────────────────────────────────────────────
    "abdul":     "abdul",
    "abdel":     "abdul",
    "abdal":     "abdul",
    "abdoul":    "abdul",
    "abd":       "abdul",
    "abdu":      "abdul",

    # ── Abdallah / Abdullah ───────────────────────────────────────────────────
    "abdallah":  "abdullah",
    "abdullah":  "abdullah",
    "abdulla":   "abdullah",
    "abdoullah": "abdullah",
    "abdalah":   "abdullah",

    # ── Aisha / Ayesha ────────────────────────────────────────────────────────
    "aisha":     "aisha",
    "ayesha":    "aisha",
    "aysha":     "aisha",
    "aesha":     "aisha",
    "aiesha":    "aisha",
    "ayisha":    "aisha",

    # ── Ibrahim / Ebrahim ─────────────────────────────────────────────────────
    "ibrahim":   "ibrahim",
    "ebrahim":   "ibrahim",
    "ebraheem":  "ibrahim",
    "ibraheem":  "ibrahim",
    "ibrahem":   "ibrahim",
    "abrahm":    "ibrahim",

    # ── Yusuf / Youssef ───────────────────────────────────────────────────────
    "yusuf":     "yusuf",
    "yousuf":    "yusuf",
    "youssef":   "yusuf",
    "yousef":    "yusuf",
    "yusef":     "yusuf",
    "yosef":     "yusuf",
    "yossuf":    "yusuf",

    # ── Hassan / Hasan ────────────────────────────────────────────────────────
    "hassan":    "hassan",
    "hasan":     "hassan",
    "hussan":    "hassan",

    # ── Hussein / Husain ─────────────────────────────────────────────────────
    "hussein":   "hussein",
    "husain":    "hussein",
    "husayn":    "hussein",
    "hussain":   "hussein",
    "hossein":   "hussein",

    # ── Osama / Usama ────────────────────────────────────────────────────────
    "osama":     "osama",
    "usama":     "osama",
    "osamah":    "osama",
    "usamah":    "osama",

    # ── Omar / Umar ──────────────────────────────────────────────────────────
    "omar":      "omar",
    "umar":      "omar",
    "omer":      "omar",

    # ── Ali ──────────────────────────────────────────────────────────────────
    "ali":       "ali",
    "aly":       "ali",

    # ── Suleiman / Suleyman ──────────────────────────────────────────────────
    "suleiman":  "suleiman",
    "suleyman":  "suleiman",
    "sulaiman":  "suleiman",
    "sulayman":  "suleiman",
    "suliman":   "suleiman",
    "sleiman":   "suleiman",

    # ── Fatima / Fatema ───────────────────────────────────────────────────────
    "fatima":    "fatima",
    "fatema":    "fatima",
    "fatemah":   "fatima",
    "fatimah":   "fatima",

    # ── Zainab / Zaynab ──────────────────────────────────────────────────────
    "zainab":    "zainab",
    "zaynab":    "zainab",
    "zeinab":    "zainab",

    # ── Khalid / Khaled ──────────────────────────────────────────────────────
    "khalid":    "khalid",
    "khaled":    "khalid",
    "caled":     "khalid",

    # ── Mustafa / Mostafa ────────────────────────────────────────────────────
    "mustafa":   "mustafa",
    "mostafa":   "mustafa",
    "moustafa":  "mustafa",
    "mustafa":   "mustafa",

    # ── Tariq / Tarek ────────────────────────────────────────────────────────
    "tariq":     "tariq",
    "tarek":     "tariq",
    "taric":     "tariq",
    "tarig":     "tariq",

    # ── Maryam / Mariam ──────────────────────────────────────────────────────
    "maryam":    "maryam",
    "mariam":    "maryam",
    "marium":    "maryam",

    # ── Nour / Nur ───────────────────────────────────────────────────────────
    "nour":      "nour",
    "nur":       "nour",
    "noor":      "nour",

    # ── Khadija / Khadijah ───────────────────────────────────────────────────
    "khadija":   "khadija",
    "khadijah":  "khadija",
    "kadeeja":   "khadija",

    # ── Layla / Leila ────────────────────────────────────────────────────────
    "layla":     "layla",
    "leila":     "layla",
    "laila":     "layla",
    "lila":      "layla",

    # ── Rashid / Rashed ──────────────────────────────────────────────────────
    "rashid":    "rashid",
    "rashed":    "rashid",
    "rasheed":   "rashid",

    # ── Saleh / Salih ────────────────────────────────────────────────────────
    "saleh":     "saleh",
    "salih":     "saleh",
    "salah":     "saleh",

    # ── Samir / Samer ────────────────────────────────────────────────────────
    "samir":     "samir",
    "samer":     "samir",

    # ── Imran / Emran ────────────────────────────────────────────────────────
    "imran":     "imran",
    "emran":     "imran",
    "emraan":    "imran",

    # ── Karim / Kareem ───────────────────────────────────────────────────────
    "karim":     "karim",
    "kareem":    "karim",

    # ── Rahim / Raheem ───────────────────────────────────────────────────────
    "rahim":     "rahim",
    "raheem":    "rahim",

    # ── Bakr / Bakir ─────────────────────────────────────────────────────────
    "bakr":      "bakr",
    "bakir":     "bakr",
    "baker":     "bakr",

    # ── Nasser / Nasir ───────────────────────────────────────────────────────
    "nasser":    "nasser",
    "nasir":     "nasser",
    "naseer":    "nasser",
    "naser":     "nasser",

    # ── Hamza / Hamzah ───────────────────────────────────────────────────────
    "hamza":     "hamza",
    "hamzah":    "hamza",
    "hamzeh":    "hamza",

    # ── Walid / Waled ────────────────────────────────────────────────────────
    "walid":     "walid",
    "waled":     "walid",
    "waleed":    "walid",

    # ── Ziad / Ziyad ─────────────────────────────────────────────────────────
    "ziad":      "ziad",
    "ziyad":     "ziad",
    "zyad":      "ziad",

    # ── Jihad / Jehad ────────────────────────────────────────────────────────
    "jihad":     "jihad",
    "jehad":     "jihad",

    # ── Jamal / Gamal ────────────────────────────────────────────────────────
    "jamal":     "jamal",
    "gamal":     "jamal",
    "djamal":    "jamal",

    # ── Faisal / Faysal ──────────────────────────────────────────────────────
    "faisal":    "faisal",
    "faysal":    "faisal",
    "faisel":    "faisal",

    # ── Nawaz / Nawwaz ───────────────────────────────────────────────────────
    "nawaz":     "nawaz",
    "nawwaz":    "nawaz",

    # ── al- prefix normalization (strip prefix for comparison) ───────────────
    # Note: "al" itself is kept as-is; compound forms resolved via tokenization
}
