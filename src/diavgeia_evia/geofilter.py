from __future__ import annotations

from .config import GEO_FILTER_STEMS


def is_in_scope(subject: str | None) -> bool:
    """True if the decision subject mentions at least one Evia / municipality
    / forestry-directorate stem. Strict mode: programme-only matches without
    a geographic anchor are dropped.
    """
    if not subject:
        return False
    for stem in GEO_FILTER_STEMS:
        if stem in subject:
            return True
    return False
