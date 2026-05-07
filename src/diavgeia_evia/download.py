from __future__ import annotations

import argparse
import logging
from pathlib import Path

from tqdm import tqdm

from .api import DiavgeiaClient
from .config import PDF_DIR
from .db import connect, mark_pdf_downloaded, rows_missing_pdf

log = logging.getLogger(__name__)


def _safe_filename(ada: str) -> str:
    # ADAs use Greek letters, digits, and a hyphen — safe for NTFS/ext.
    # Replace forward slash just in case.
    return ada.replace("/", "_") + ".pdf"


def run(limit: int | None = None, ada: str | None = None) -> None:
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    client = DiavgeiaClient()
    conn = connect()
    try:
        if ada:
            cur = conn.execute("SELECT ada, document_url FROM decisions WHERE ada = ?", (ada,))
            rows = cur.fetchall()
            if not rows:
                log.error("ADA %s not found in DB. Run `collect` first or check spelling.", ada)
                return
        else:
            rows = list(rows_missing_pdf(conn, limit=limit))

        log.info("Downloading %d PDFs to %s", len(rows), PDF_DIR)

        ok = skipped = failed = 0
        for row in tqdm(rows, desc="pdfs", unit="file"):
            ada_v = row["ada"]
            dest = PDF_DIR / _safe_filename(ada_v)
            if dest.exists() and dest.stat().st_size > 0:
                mark_pdf_downloaded(conn, ada_v, dest)
                conn.commit()
                skipped += 1
                continue
            try:
                written = client.download_pdf(ada_v, dest)
                if written < 1024:
                    log.warning("Suspiciously small file for %s (%d bytes) — keeping but flagging", ada_v, written)
                mark_pdf_downloaded(conn, ada_v, dest)
                conn.commit()
                ok += 1
            except Exception as exc:
                log.error("Failed %s: %s", ada_v, exc)
                # Remove partial file so a re-run retries cleanly.
                if dest.exists():
                    try:
                        dest.unlink()
                    except OSError:
                        pass
                failed += 1
        log.info("Done. downloaded=%d skipped=%d failed=%d", ok, skipped, failed)
    finally:
        conn.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Download Diavgeia PDFs for collected decisions.")
    parser.add_argument("--limit", type=int, default=None, help="Only download N files (smoke-test).")
    parser.add_argument("--ada", default=None, help="Download a specific ADA.")
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    run(limit=args.limit, ada=args.ada)


if __name__ == "__main__":
    main()
