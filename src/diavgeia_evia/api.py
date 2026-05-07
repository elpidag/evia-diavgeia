from __future__ import annotations

import logging
import time
from typing import Iterator

import requests
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from .config import (
    DOC_URL_TEMPLATE,
    PAGE_SIZE,
    REQUEST_DELAY_SECONDS,
    SEARCH_URL,
    USER_AGENT,
)

log = logging.getLogger(__name__)


class TransientHTTPError(RuntimeError):
    """5xx / 429 — worth retrying."""


def _is_transient(exc: BaseException) -> bool:
    return isinstance(exc, (requests.ConnectionError, requests.Timeout, TransientHTTPError))


class DiavgeiaClient:
    def __init__(self, session: requests.Session | None = None) -> None:
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json"})
        self._last_request_at = 0.0

    def _throttle(self) -> None:
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < REQUEST_DELAY_SECONDS:
            time.sleep(REQUEST_DELAY_SECONDS - elapsed)
        self._last_request_at = time.monotonic()

    @retry(
        retry=retry_if_exception_type((requests.ConnectionError, requests.Timeout, TransientHTTPError)),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        stop=stop_after_attempt(5),
        reraise=True,
    )
    def _get_json(self, url: str, params: dict) -> dict:
        self._throttle()
        resp = self.session.get(url, params=params, timeout=30)
        if resp.status_code == 429 or 500 <= resp.status_code < 600:
            raise TransientHTTPError(f"{resp.status_code} from {resp.url}")
        resp.raise_for_status()
        return resp.json()

    def search_page(self, lucene: str, page: int = 0, size: int = PAGE_SIZE) -> dict:
        """One page of results. Returns the raw JSON: {decisions: [...], info: {...}}."""
        params = {"q": lucene, "page": page, "size": size}
        return self._get_json(SEARCH_URL, params)

    def search_all(self, lucene: str, size: int = PAGE_SIZE) -> Iterator[dict]:
        """Yield every decision matching `lucene`, paginating until exhausted."""
        page = 0
        while True:
            payload = self.search_page(lucene, page=page, size=size)
            decisions = payload.get("decisions", []) or []
            info = payload.get("info", {}) or {}
            total = int(info.get("total", 0))
            for d in decisions:
                yield d
            fetched = (page + 1) * size
            if not decisions or fetched >= total:
                return
            page += 1

    def search_total(self, lucene: str) -> int:
        """Cheap call: just `info.total` for a query (size=1)."""
        payload = self.search_page(lucene, page=0, size=1)
        return int((payload.get("info") or {}).get("total", 0))

    @retry(
        retry=retry_if_exception_type((requests.ConnectionError, requests.Timeout, TransientHTTPError)),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        stop=stop_after_attempt(5),
        reraise=True,
    )
    def download_pdf(self, ada: str, dest_path) -> int:
        """Stream the PDF to disk. Returns bytes written."""
        self._throttle()
        url = DOC_URL_TEMPLATE.format(ada=ada)
        with self.session.get(url, stream=True, timeout=60, allow_redirects=True) as resp:
            if resp.status_code == 429 or 500 <= resp.status_code < 600:
                raise TransientHTTPError(f"{resp.status_code} from {resp.url}")
            resp.raise_for_status()
            written = 0
            with open(dest_path, "wb") as fh:
                for chunk in resp.iter_content(chunk_size=64 * 1024):
                    if chunk:
                        fh.write(chunk)
                        written += len(chunk)
            return written


def _smoke() -> None:
    """Tiny CLI smoke test: hit subject:"AntiNERO" and print the first hit."""
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    client = DiavgeiaClient()
    payload = client.search_page('subject:"AntiNERO"', page=0, size=3)
    info = payload.get("info") or {}
    print(f"echoed query: {info.get('query')}")
    print(f"total: {info.get('total')}  actualSize: {info.get('actualSize')}")
    for d in payload.get("decisions", []):
        print(f"  {d.get('ada')}  {d.get('decisionTypeId')}  {d.get('subject')[:90]}")


if __name__ == "__main__":
    _smoke()
