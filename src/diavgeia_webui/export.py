from __future__ import annotations

import csv
import io
import sqlite3
from typing import Iterator

EXPORT_COLUMNS = [
    "ada", "issue_date", "organization_id", "decision_type_id", "protocol_number",
    "subject", "document_url", "matched_keywords",
    "category", "relevance", "type_of_act", "notes", "updated_at",
]


def stream_csv(conn: sqlite3.Connection) -> Iterator[bytes]:
    """Yield UTF-8-with-BOM CSV bytes, one row at a time. Caller streams the
    response so we never buffer 548+ rows in memory."""
    yield "﻿".encode("utf-8")  # BOM for Excel
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(EXPORT_COLUMNS)
    yield buffer.getvalue().encode("utf-8")
    buffer.seek(0)
    buffer.truncate(0)

    cur = conn.execute(
        f"""
        SELECT {", ".join("d." + c if c in {
            "ada","issue_date","organization_id","decision_type_id",
            "protocol_number","subject","document_url","matched_keywords"
        } else "a." + c for c in EXPORT_COLUMNS)}
        FROM decisions d
        LEFT JOIN ann.annotations a USING (ada)
        ORDER BY d.issue_date DESC, d.ada
        """
    )
    for row in cur:
        writer.writerow([row[c] for c in EXPORT_COLUMNS])
        yield buffer.getvalue().encode("utf-8")
        buffer.seek(0)
        buffer.truncate(0)
