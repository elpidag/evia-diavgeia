from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any

from .models import AnnotationIn, Filters

PAGE_SIZE = 50


def _build_where(filters: Filters) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if filters.q:
        clauses.append("d.subject LIKE ? COLLATE NOCASE")
        params.append(f"%{filters.q}%")
    if filters.org:
        clauses.append("d.organization_id = ?")
        params.append(filters.org)
    if filters.type:
        clauses.append("d.decision_type_id = ?")
        params.append(filters.type)
    if filters.relevance:
        if filters.relevance == "unset":
            clauses.append("a.relevance IS NULL")
        else:
            clauses.append("a.relevance = ?")
            params.append(filters.relevance)
    if filters.category:
        if filters.category == "unset":
            clauses.append("a.category IS NULL")
        else:
            clauses.append("a.category = ?")
            params.append(filters.category)
    if filters.unannotated_only:
        clauses.append("a.updated_at IS NULL")
    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    return where_sql, params


def list_decisions(
    conn: sqlite3.Connection,
    filters: Filters,
    page_size: int = PAGE_SIZE,
) -> tuple[list[sqlite3.Row], int]:
    where_sql, params = _build_where(filters)
    offset = (filters.page - 1) * page_size

    count_sql = f"""
        SELECT COUNT(*) AS n
        FROM decisions d
        LEFT JOIN ann.annotations a USING (ada)
        {where_sql}
    """
    total = int(conn.execute(count_sql, params).fetchone()["n"])

    list_sql = f"""
        SELECT
            d.ada, d.subject, d.issue_date, d.organization_id,
            d.decision_type_id, d.protocol_number, d.document_url,
            d.matched_keywords,
            a.category, a.relevance, a.type_of_act, a.notes, a.updated_at
        FROM decisions d
        LEFT JOIN ann.annotations a USING (ada)
        {where_sql}
        ORDER BY d.issue_date DESC, d.ada
        LIMIT ? OFFSET ?
    """
    rows = conn.execute(list_sql, params + [page_size, offset]).fetchall()
    return rows, total


def distinct_orgs(conn: sqlite3.Connection) -> list[str]:
    return [
        r["organization_id"]
        for r in conn.execute(
            "SELECT DISTINCT organization_id FROM decisions "
            "WHERE organization_id IS NOT NULL ORDER BY organization_id"
        )
    ]


def distinct_types(conn: sqlite3.Connection) -> list[str]:
    return [
        r["decision_type_id"]
        for r in conn.execute(
            "SELECT DISTINCT decision_type_id FROM decisions "
            "WHERE decision_type_id IS NOT NULL ORDER BY decision_type_id"
        )
    ]


def ada_exists(conn: sqlite3.Connection, ada: str) -> bool:
    return conn.execute("SELECT 1 FROM decisions WHERE ada = ?", (ada,)).fetchone() is not None


def get_annotation(conn: sqlite3.Connection, ada: str) -> sqlite3.Row | None:
    return conn.execute("SELECT * FROM ann.annotations WHERE ada = ?", (ada,)).fetchone()


def upsert_annotation(conn: sqlite3.Connection, ada: str, payload: AnnotationIn) -> None:
    """Idempotent upsert. Stores NULLs for unset dropdowns so the user can
    leave dropdowns blank and still save a notes-only annotation."""
    now = datetime.now(tz=timezone.utc).isoformat(timespec="seconds")
    conn.execute(
        """
        INSERT INTO ann.annotations (ada, category, relevance, type_of_act, notes, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT(ada) DO UPDATE SET
            category    = excluded.category,
            relevance   = excluded.relevance,
            type_of_act = excluded.type_of_act,
            notes       = excluded.notes,
            updated_at  = excluded.updated_at
        """,
        (
            ada,
            payload.category,
            payload.relevance,
            payload.type_of_act,
            (payload.notes or "").strip() or None,
            now,
        ),
    )
    conn.commit()
