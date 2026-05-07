"""Quick spot-check of data/diavgeia.sqlite."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "data" / "diavgeia.sqlite"


def main() -> None:
    limit = int(sys.argv[1]) if len(sys.argv) > 1 else 15
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    total = conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0]
    print(f"DB: {DB}\nTOTAL ROWS: {total}\n")

    print(f"--- Most recent {limit} ---")
    rows = conn.execute(
        """
        SELECT ada, issue_date, organization_id, decision_type_id,
               substr(subject, 1, 160) AS subj, matched_keywords
        FROM decisions
        ORDER BY issue_date DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    for r in rows:
        print(f"{r['ada']} | {r['issue_date']} | org={r['organization_id']:>10} | type={r['decision_type_id']}")
        print(f"   {r['subj']}")
        mk = (r['matched_keywords'] or '')
        if len(mk) > 130:
            mk = mk[:130] + "…"
        print(f"   matched: {mk}\n")

    print("--- Decision type histogram ---")
    for r in conn.execute(
        "SELECT decision_type_id, COUNT(*) AS n FROM decisions GROUP BY decision_type_id ORDER BY n DESC"
    ):
        print(f"  {r['decision_type_id']:>10}  {r['n']}")

    print("\n--- Top 10 organizations ---")
    for r in conn.execute(
        "SELECT organization_id, COUNT(*) AS n FROM decisions GROUP BY organization_id ORDER BY n DESC LIMIT 10"
    ):
        print(f"  {r['organization_id']:>12}  {r['n']}")


if __name__ == "__main__":
    main()
