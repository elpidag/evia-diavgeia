"""Print every column of one decision row, plus the parsed raw_json.

Usage:
    python scripts/show_one.py                       # prints the most recent
    python scripts/show_one.py 90ΧΩ4653Π8-ΞΨ9        # prints a specific ADA
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "data" / "diavgeia.sqlite"


def main() -> None:
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row

    if len(sys.argv) > 1:
        ada = sys.argv[1]
        row = conn.execute("SELECT * FROM decisions WHERE ada = ?", (ada,)).fetchone()
        if row is None:
            print(f"No row with ada={ada}")
            return
    else:
        row = conn.execute(
            "SELECT * FROM decisions ORDER BY issue_date DESC LIMIT 1"
        ).fetchone()

    print("=" * 80)
    print("STORED COLUMNS (the SQLite schema)")
    print("=" * 80)
    for key in row.keys():
        if key == "raw_json":
            continue
        val = row[key]
        if val is None:
            val_repr = "NULL"
        else:
            s = str(val)
            val_repr = s if len(s) <= 200 else s[:200] + " …"
        print(f"{key:>22} : {val_repr}")

    print()
    print("=" * 80)
    print("RAW JSON (the full Diavgeia API payload, parsed)")
    print("=" * 80)
    if row["raw_json"]:
        payload = json.loads(row["raw_json"])
        print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
