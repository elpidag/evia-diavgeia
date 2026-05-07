from __future__ import annotations

from dataclasses import dataclass

from .config import ACTIVITY_KEYWORDS, GEO_KEYWORDS, PROGRAMME_KEYWORDS
from .windows import Window


@dataclass(frozen=True)
class Query:
    label: str       # short human-readable id, recorded in matched_keywords
    lucene: str      # full Lucene string ready for the API


def _quote(term: str) -> str:
    # Lucene phrase quoting; no embedded double-quotes expected in our terms.
    return f'subject:"{term}"'


def build_queries(window: Window) -> list[Query]:
    """Return all Lucene queries to run for a given date window.

    Two query families:
      - programme keyword alone (each programme term)
      - activity keyword AND geo keyword (cartesian product)
    All are AND-ed with the window's issueDate clause.
    """
    date_clause = window.lucene_clause()
    out: list[Query] = []

    for programme in PROGRAMME_KEYWORDS:
        out.append(
            Query(
                label=f"programme:{programme}",
                lucene=f"{_quote(programme)} AND {date_clause}",
            )
        )

    for activity in ACTIVITY_KEYWORDS:
        for geo in GEO_KEYWORDS:
            out.append(
                Query(
                    label=f"activity:{activity}|geo:{geo}",
                    lucene=f"{_quote(activity)} AND {_quote(geo)} AND {date_clause}",
                )
            )

    return out
