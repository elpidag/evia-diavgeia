# diavgeia-evia

Pulls decisions and PDFs from [Διαύγεια](https://diavgeia.gov.gr) about the **August 2021 North-Evia wildfire recovery** — works under the **AntiNERO** national programme and other Πράσινο Ταμείο / Recovery Fund schemes — within:

- **Δήμος Μαντουδίου – Λίμνης – Αγίας Άννας**
- **Δήμος Ιστιαίας – Αιδηψού**

(plus the overlapping Δασαρχείο Λίμνης / Δασαρχείο Ιστιαίας jurisdictions).

## Setup

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e .
```

## Usage (two-stage)

### 1. Collect metadata

```powershell
python -m diavgeia_evia.collect
```

Walks 6-month windows from 2021-08-03 → today, runs each Lucene keyword query, applies a strict subject-text geo filter, and upserts into `data/diavgeia.sqlite`. Then exports `data/decisions.csv`.

Useful flags:

- `--since 2024-01-01` / `--until 2024-07-01` — narrow the date range
- `--dry-run` — print per-query totals without writing the DB
- `--smoke` — single-query smoke test against `subject:"AntiNERO"` for the last window

### 2. Download PDFs

```powershell
python -m diavgeia_evia.download
```

Reads `data/diavgeia.sqlite`, downloads each decision PDF to `data/pdfs/<ADA>.pdf`, skips files already on disk. Records `pdf_path` and `pdf_downloaded_at` per row.

Flags:

- `--limit 5` — safe spot-check
- `--ada Ψ7ΜΦ4653Π8-ΔΚΜ` — fetch a specific decision

## API notes

- Endpoint: `GET https://diavgeia.gov.gr/luminapi/opendata/search/advanced`
- Query language: Lucene (`subject:"…" AND issueDate:[DT(...) TO DT(...)]`)
- The API silently clamps date ranges to ~6 months — we chunk on the client.
- PDF download: `https://diavgeia.gov.gr/doc/{ADA}` (no auth).

## 3. Annotate in the browser

```powershell
python -m uvicorn diavgeia_webui.app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/ in your browser. You get one card per decision
(50 per page, 11 pages for 548 decisions) with:

- subject as title, ADA, organisation, issue date, decision type, protocol
- a deduped chip list of the keyword queries that matched the row
- "open pdf ↗" link to https://diavgeia.gov.gr/doc/<ADA>
- three dropdowns — `category` (Antinero / Green Fund / Other), `relevance`
  (high / uncertain / none), `type_of_act` (prosklisi / apofasi / sumvasi /
  anathesi / paralavi / plirwmi) — plus a free-text notes box and a save
  button. Once saved, the card grows a green left-border and a "✓ saved" badge.

A filter bar at the top lets you narrow by org, type, category, relevance,
or "unannotated only", plus a free-text subject search.

Annotations are persisted to `data/annotations.sqlite` — a separate file
from the scraper's `data/diavgeia.sqlite`, so re-running the scraper can
never overwrite human work. Click "⬇ Export CSV" in the top bar to dump
the joined `decisions LEFT JOIN annotations` table for Excel review.

```
.\.venv\Scripts\Activate.ps1
python -m uvicorn diavgeia_webui.app:app --host 127.0.0.1 --port 8000
```

## Layout

```
src/diavgeia_evia/             # the scraper
  config.py     KEYWORDS, GEO stems, dates, BASE_URL
  api.py        DiavgeiaClient — search_advanced, get_pdf, paginator
  windows.py    6-month date windows
  queries.py    keyword × geo Lucene query matrix
  geofilter.py  strict subject filter
  db.py         SQLite schema + upsert + CSV export
  collect.py    CLI: metadata harvest
  download.py   CLI: PDF fetch

src/diavgeia_webui/            # the annotation UI
  app.py        FastAPI — index page, save endpoint, /export.csv, /healthz
  db.py         opens decisions read-only, ATTACHes annotations RW
  models.py     Pydantic enums (Category / Relevance / TypeOfAct) + Filters
  queries.py    list_decisions(filters, page) + upsert_annotation(ada, payload)
  export.py     streaming CSV (decisions LEFT JOIN annotations)
  templates/    base.html, index.html, _card.html, _saved_badge.html
  static/       styles.css (dark blue Consultocracy-inspired theme)

data/
  diavgeia.sqlite     scraper output (source of truth, opened ?mode=ro by UI)
  annotations.sqlite  annotation UI output (separate file by design)
  decisions.csv, pdfs/
```
