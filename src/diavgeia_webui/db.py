from __future__ import annotations

import sqlite3
from pathlib import Path

from diavgeia_evia.config import DB_PATH as DECISIONS_DB_PATH

ANNOTATIONS_DB_PATH: Path = DECISIONS_DB_PATH.parent / "annotations.sqlite"

ANNOTATIONS_SCHEMA = """
CREATE TABLE IF NOT EXISTS annotations (
    ada         TEXT PRIMARY KEY,
    category    TEXT CHECK (category    IN ('Antinero','Green Fund','Other')),
    relevance   TEXT CHECK (relevance   IN ('high','uncertain','none')),
    type_of_act TEXT CHECK (type_of_act IN ('prosklisi','apofasi','sumvasi','anathesi','paralavi','plirwmi')),
    notes       TEXT,
    updated_at  TEXT NOT NULL
);
"""


def init_annotations_db() -> None:
    """Create annotations.sqlite + schema if missing. Called once at startup."""
    ANNOTATIONS_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(ANNOTATIONS_DB_PATH)
    try:
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.executescript(ANNOTATIONS_SCHEMA)
        conn.commit()
    finally:
        conn.close()


def connect() -> sqlite3.Connection:
    """Open the decisions DB read-only and ATTACH the annotations DB read/write
    under alias `ann`. A LEFT JOIN against `ann.annotations` gives us the user's
    classifications inline with each decision row.
    """
    if not DECISIONS_DB_PATH.exists():
        raise FileNotFoundError(
            f"{DECISIONS_DB_PATH} not found. Run `python -m diavgeia_evia.collect` first."
        )

    ro_uri = f"file:{DECISIONS_DB_PATH.as_posix()}?mode=ro"
    conn = sqlite3.connect(ro_uri, uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("ATTACH DATABASE ? AS ann", (str(ANNOTATIONS_DB_PATH),))
    # Foreign keys not used — alignment is enforced in the API layer.
    return conn
