"""
config.py — تنظیمات مرکزی سیستم
"""
from pathlib import Path

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR        = Path(__file__).parent
DATA_DIR        = BASE_DIR / "data"
OUTPUT_DIR      = BASE_DIR / "output"
LOG_DIR         = BASE_DIR / "logs"

FARSNET_DIR     = DATA_DIR / "farsnet"
CSV_DIR         = DATA_DIR / "csv"
TECHNOLOGY_DIR  = DATA_DIR / "technology"

# ── Output files ──────────────────────────────────────────────────────────────
OUTPUT_TXT      = OUTPUT_DIR / "synonyms.txt"       # main deliverable
OUTPUT_JSON     = OUTPUT_DIR / "synonyms.json"
OUTPUT_CSV      = OUTPUT_DIR / "synonyms.csv"
STATS_FILE      = OUTPUT_DIR / "build_stats.json"

# ── Source registry ───────────────────────────────────────────────────────────
# priority: 1 (low) … 5 (high)
SOURCES: dict = {
    "farsnet":      {"priority": 5, "enabled": True,  "label": "FarsNet"},
    "csv":          {"priority": 4, "enabled": True,  "label": "فرهنگ واژگان فارسی (Open Source)"},
    "farhangestan": {"priority": 4, "enabled": True,  "label": "فرهنگستان زبان فارسی"},
    "dehkhoda":     {"priority": 3, "enabled": True,  "label": "لغت‌نامه دهخدا"},
    "wikipedia":    {"priority": 3, "enabled": True,  "label": "ویکی‌پدیا فارسی"},
    "technology":   {"priority": 5, "enabled": True,  "label": "اصطلاحات فناوری"},
}

# ── Word filtering ────────────────────────────────────────────────────────────
MIN_WORD_LENGTH = 2
MAX_WORD_LENGTH = 60
MIN_GROUP_SIZE  = 2      # minimum synonyms to emit a group
MAX_GROUP_SIZE  = 100    # safety cap

# ── Wikipedia API ─────────────────────────────────────────────────────────────
WIKIPEDIA_API       = "https://fa.wikipedia.org/w/api.php"
WIKIPEDIA_DELAY     = 0.3        # seconds between requests
WIKIPEDIA_MAX_PAGES = 300        # cap redirects per session

# ── Farhangestan scraping ─────────────────────────────────────────────────────
FARHANGESTAN_URL    = "https://apll.ir/search/word"
FARHANGESTAN_DELAY  = 0.5

# ── Output format ─────────────────────────────────────────────────────────────
SYNONYM_SEPARATOR   = "\t"   # between words on the same line
GROUP_SEPARATOR     = "\n"   # between synonym groups

# ── Processing ────────────────────────────────────────────────────────────────
REQUEST_TIMEOUT = 10          # HTTP timeout in seconds
MAX_RETRIES     = 3
