from __future__ import annotations

import argparse
import logging
from datetime import date, datetime

from tqdm import tqdm

from .api import DiavgeiaClient
from .config import DATE_START, PAGE_SIZE
from .db import connect, export_csv, upsert_decision
from .geofilter import is_in_scope
from .queries import build_queries
from .windows import generate_windows

log = logging.getLogger(__name__)


def _parse_date(s: str) -> date:
    return datetime.strptime(s, "%Y-%m-%d").date()


def _smoke(client: DiavgeiaClient) -> None:
    """Hit subject:"AntiNERO" alone for the most recent 6-month window."""
    payload = client.search_page('subject:"AntiNERO"', page=0, size=5)
    info = payload.get("info") or {}
    print(f"echoed query: {info.get('query')}")
    print(f"total: {info.get('total')}")
    for d in payload.get("decisions", []):
        subj = (d.get("subject") or "")[:100]
        print(f"  {d.get('ada')}  type={d.get('decisionTypeId')}  org={d.get('organizationId')}  {subj}")


def run(
    since: date,
    until: date,
    *,
    dry_run: bool = False,
) -> None:
    client = DiavgeiaClient()
    windows = generate_windows(since, until)
    log.info("Generated %d windows from %s to %s", len(windows), since, until)

    conn = None if dry_run else connect()

    total_seen = 0
    total_in_scope = 0
    total_new = 0

    try:
        for window in windows:
            queries = build_queries(window)
            log.info("Window %s — %d queries", window.label(), len(queries))
            for q in tqdm(queries, desc=f"win {window.label()}", unit="q", leave=False):
                if dry_run:
                    total = client.search_total(q.lucene)
                    if total > 0:
                        log.info("  [%s] %d hits — %s", q.label, total, _shorten(q.lucene))
                    continue

                for decision in client.search_all(q.lucene, size=PAGE_SIZE):
                    total_seen += 1
                    if not is_in_scope(decision.get("subject")):
                        continue
                    total_in_scope += 1
                    if upsert_decision(conn, decision, q.label):
                        total_new += 1
                conn.commit()

        if not dry_run and conn is not None:
            n, path = export_csv(conn)
            log.info("Exported %d rows to %s", n, path)
    finally:
        if conn is not None:
            conn.close()

    log.info(
        "Done. seen=%d in_scope=%d new=%d (dry_run=%s)",
        total_seen, total_in_scope, total_new, dry_run,
    )


def _shorten(s: str, n: int = 120) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect Diavgeia decisions for North-Evia recovery research.")
    parser.add_argument("--since", type=_parse_date, default=DATE_START, help="ISO date (default: 2021-08-01)")
    parser.add_argument("--until", type=_parse_date, default=date.today(), help="ISO date (default: today)")
    parser.add_argument("--dry-run", action="store_true", help="Print per-query totals; do not write the DB.")
    parser.add_argument("--smoke", action="store_true", help="Single-query smoke test against subject:\"AntiNERO\".")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    if args.smoke:
        _smoke(DiavgeiaClient())
        return

    run(since=args.since, until=args.until, dry_run=args.dry_run)


if __name__ == "__main__":
    main()
