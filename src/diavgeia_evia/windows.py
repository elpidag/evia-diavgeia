from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from dateutil.relativedelta import relativedelta


@dataclass(frozen=True)
class Window:
    start: date
    end: date

    def lucene_clause(self) -> str:
        return (
            f"issueDate:[DT({self.start.isoformat()}T00:00:00) "
            f"TO DT({self.end.isoformat()}T23:59:59)]"
        )

    def label(self) -> str:
        return f"{self.start.isoformat()}..{self.end.isoformat()}"


def generate_windows(
    start: date,
    end: date,
    months: int = 6,
    overlap_days: int = 1,
) -> list[Window]:
    """Slice [start, end] into <=6-month windows.

    The API silently clamps each query to a 6-month range, so we generate
    overlapping windows to avoid losing decisions on the boundary day.
    """
    if start > end:
        raise ValueError(f"start {start} is after end {end}")
    windows: list[Window] = []
    cursor = start
    overlap = timedelta(days=overlap_days)
    while cursor <= end:
        next_cursor = cursor + relativedelta(months=months)
        win_end = min(next_cursor - timedelta(days=1), end)
        windows.append(Window(start=cursor, end=win_end))
        if win_end >= end:
            break
        cursor = win_end + timedelta(days=1) - overlap
    return windows
