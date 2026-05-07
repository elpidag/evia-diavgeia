from __future__ import annotations

import csv
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

from .config import CSV_PATH, DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS decisions (
    ada TEXT PRIMARY KEY,
    subject TEXT,
    issue_date TEXT,
    organization_id TEXT,
    decision_type_id TEXT,
    protocol_number TEXT,
    document_url TEXT,
    matched_keywords TEXT,
    raw_json TEXT,
    pdf_path TEXT,
    pdf_downloaded_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_issue_date ON decisions(issue_date);
CREATE INDEX IF NOT EXISTS idx_org ON decisions(organization_id);
"""


def connect(db_path: Path = DB_PATH) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def _epoch_ms_to_iso(ms: int | None) -> str | None:
    if ms is None:
        return None
    try:
        dt = datetime.fromtimestamp(int(ms) / 1000, tz=timezone.utc)
        return dt.date().isoformat()
    except (ValueError, OSError):
        return None


def upsert_decision(
    conn: sqlite3.Connection,
    decision: dict,
    matched_label: str,
) -> bool:
    """Insert or merge. Returns True if this was a new ADA."""
    ada = decision.get("ada")
    if not ada:
        return False
    issue_iso = _epoch_ms_to_iso(decision.get("issueDate"))
    raw = json.dumps(decision, ensure_ascii=False)

    cur = conn.execute("SELECT matched_keywords FROM decisions WHERE ada = ?", (ada,))
    row = cur.fetchone()
    if row is None:
        conn.execute(
            """
            INSERT INTO decisions (
                ada, subject, issue_date, organization_id, decision_type_id,
                protocol_number, document_url, matched_keywords, raw_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ada,
                decision.get("subject"),
                issue_iso,
                decision.get("organizationId"),
                decision.get("decisionTypeId"),
                decision.get("protocolNumber"),
                decision.get("documentUrl") or f"https://diavgeia.gov.gr/doc/{ada}",
                matched_label,
                raw,
            ),
        )
        return True

    existing = (row["matched_keywords"] or "").split("|") if row["matched_keywords"] else []
    if matched_label not in existing:
        existing.append(matched_label)
        conn.execute(
            "UPDATE decisions SET matched_keywords = ? WHERE ada = ?",
            ("|".join(existing), ada),
        )
    return False


def mark_pdf_downloaded(conn: sqlite3.Connection, ada: str, path: Path) -> None:
    conn.execute(
        "UPDATE decisions SET pdf_path = ?, pdf_downloaded_at = ? WHERE ada = ?",
        (str(path), datetime.now(tz=timezone.utc).isoformat(timespec="seconds"), ada),
    )


def rows_missing_pdf(conn: sqlite3.Connection, limit: int | None = None) -> Iterable[sqlite3.Row]:
    sql = "SELECT ada, document_url FROM decisions WHERE pdf_path IS NULL ORDER BY issue_date DESC"
    if limit is not None:
        sql += f" LIMIT {int(limit)}"
    return conn.execute(sql).fetchall()


def export_csv(conn: sqlite3.Connection, csv_path: Path = CSV_PATH) -> tuple[int, Path]:
    """Atomic CSV write: first a tempfile, then os.replace. If the target is
    locked (e.g. open in Excel), fall back to a timestamped sibling file and
    log a warning so the export always succeeds."""
    import logging
    import os
    from datetime import datetime, timezone

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    cols = [
        "ada", "issue_date", "organization_id", "decision_type_id",
        "protocol_number", "subject", "document_url", "matched_keywords",
        "pdf_path",
    ]
    tmp_path = csv_path.with_suffix(".csv.tmp")
    cur = conn.execute(f"SELECT {', '.join(cols)} FROM decisions ORDER BY issue_date DESC")
    written = 0
    with open(tmp_path, "w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(cols)
        for row in cur:
            writer.writerow([row[c] for c in cols])
            written += 1

    target = csv_path
    try:
        os.replace(tmp_path, target)
    except PermissionError:
        ts = datetime.now(tz=timezone.utc).strftime("%Y%m%dT%H%M%S")
        target = csv_path.with_name(f"{csv_path.stem}.{ts}.csv")
        os.replace(tmp_path, target)
        logging.warning(
            "%s was locked (open in Excel?). Wrote %s instead.",
            csv_path, target,
        )
    return written, target
