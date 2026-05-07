from __future__ import annotations

from datetime import date
from pathlib import Path

BASE_URL = "https://diavgeia.gov.gr/luminapi/opendata"
SEARCH_URL = f"{BASE_URL}/search/advanced"
DOC_URL_TEMPLATE = "https://diavgeia.gov.gr/doc/{ada}"
USER_AGENT = "diavgeia-evia-research/0.1 (contact: a.apostolidis94@gmail.com)"

# The fire started 2021-08-03. Search the day before to be safe.
DATE_START: date = date(2021, 8, 1)
# DATE_END is computed at runtime as date.today() in the CLI layer.

# Project root resolves to the package's grandparent (src/diavgeia_evia/.. /..).
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "diavgeia.sqlite"
CSV_PATH = DATA_DIR / "decisions.csv"
PDF_DIR = DATA_DIR / "pdfs"

# ---- Keyword strategy ---------------------------------------------------
# "Programme" keywords are tight enough to use without a geo AND-clause —
# we apply the geo filter client-side after the fetch.
PROGRAMME_KEYWORDS: list[str] = [
    # Official documents always use Latin "AntiNERO" — Greek-script variants
    # ("Αντι-νερό" / "Αντινερό") get tokenised by Lucene around the hyphen and
    # match thousands of unrelated drinking-water (πόσιμο νερό) decisions.
    "AntiNERO",
    "Εθνικό Σχέδιο Αναδάσωσης",
    "Πρόγραμμα Προστασίας Δασών",
]

# "Activity" keywords are too broad on their own — they get AND-ed with one
# of the GEO_KEYWORDS in queries.py.
ACTIVITY_KEYWORDS: list[str] = [
    "αναδάσωση",
    "αναδασώσεις",
    "αναδασωτέα",
    "αντιπυρική προστασία",
    "αντιπυρικές ζώνες",
    "μικτές αντιπυρικές ζώνες",
    "καθαρισμοί δασών",
    "προληπτικοί καθαρισμοί",
    "δασικό οδικό δίκτυο",
    "αντιδιαβρωτικά",
    "αντιπλημμυρικά",
    "κορμοδέματα",
    "κορμοφράγματα",
    "Πράσινο Ταμείο",
    "πυρόπληκτα",
    "πυρόπληκτες περιοχές",
]

GEO_KEYWORDS: list[str] = [
    "Εύβοια",
    "Εύβοιας",
    "Ευβοίας",
    "Βόρεια Εύβοια",
    "Μαντουδίου",
    "Λίμνης",
    "Αγίας Άννας",
    "Ιστιαίας",
    "Αιδηψού",
    "Δασαρχείο Λίμνης",
    "Δασαρχείο Ιστιαίας",
]

# Strict client-side subject filter. Bare "Λίμνη" / "Αγία Άννα" are too generic
# (many other places named that across Greece), so we require either an
# unambiguous Evia/municipality anchor, or one of the specific Evia
# administrative phrases that disambiguate "Λίμνης" / "Αγίας Άννας".
GEO_FILTER_STEMS: list[str] = [
    "Εύβοι",                      # Εύβοια / Εύβοιας
    "Ευβοί",                      # Ευβοίας / Εύβοϊκ
    "Ευβοϊκ",
    "Μαντουδ",                    # Μαντουδίου / Μαντούδι
    "Ιστιαί",                     # Ιστιαία / Ιστιαίας
    "Αιδηψ",                      # Αιδηψός / Αιδηψού / Λουτρά Αιδηψού
    "Βόρεια Εύβοια",
    "Βορείου Ευβοϊκού",
    "Δασαρχείο Λίμνης",
    "Δασαρχείο Ιστιαίας",
    "Διεύθυνση Δασών Εύβοιας",
    "Δ/νση Δασών Εύβοιας",
    # The two municipalities (full official names — these appear verbatim in
    # municipal council decisions even when the rest of the subject is generic).
    "Μαντουδίου-Λίμνης-Αγίας Άννας",
    "Μαντουδίου - Λίμνης - Αγίας Άννας",
    "Ιστιαίας-Αιδηψού",
    "Ιστιαίας - Αιδηψού",
]

# Politeness — Diavgeia publishes no rate limit; ~1 req/s is well-behaved.
REQUEST_DELAY_SECONDS = 1.0
PAGE_SIZE = 100  # max results per request; 100 keeps page count low without straining the server.
