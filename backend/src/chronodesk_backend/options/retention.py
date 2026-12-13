"""Keeps the options table small: hourly detail for recent days, one snapshot a day after that.

Every hourly snapshot is ~1,000 rows (~3 GB a year). After OPTIONS_HOURLY_DAYS days
only the snapshot nearest 08:00 UTC (Deribit settlement) of each day is kept, so
expired contracts stay in the history at daily resolution. News is never deleted.

Runs daily from the scheduler; by hand: uv run python -m chronodesk_backend.options.retention
"""

import logging
from collections.abc import Iterable
from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.engine import Engine

from chronodesk_backend.config import OPTIONS_DAILY_HOUR_UTC, OPTIONS_HOURLY_DAYS
from chronodesk_backend.db import engine as default_engine
from chronodesk_backend.db import options_snapshots

log = logging.getLogger(__name__)


def hourly_cutoff(now: datetime, hourly_days: int = OPTIONS_HOURLY_DAYS) -> datetime:
    """Start (00:00 UTC) of the oldest day that still keeps every snapshot.

    Rounding down to a whole day means a day is only thinned once it is
    completely outside the hourly window, never cut in the middle."""
    day = (now.astimezone(timezone.utc) - timedelta(days=hourly_days)).date()
    return datetime.combine(day, time(0), tzinfo=timezone.utc)


def pick_keepers(
    times: Iterable[datetime], cutoff: datetime, hour: int = OPTIONS_DAILY_HOUR_UTC
) -> set[datetime]:
    """Which snapshot times survive.

    - at or after `cutoff`: all of them
    - before `cutoff`: per UTC day, the one closest to `hour`:00 (earlier wins a tie)
    """
    keep: set[datetime] = set()
    best: dict[date, tuple[float, datetime]] = {}
    for t in times:
        if t >= cutoff:
            keep.add(t)
            continue
        utc = t.astimezone(timezone.utc)
        target = datetime.combine(utc.date(), time(hour), tzinfo=timezone.utc)
        key = (abs((utc - target).total_seconds()), utc)
        if utc.date() not in best or key < best[utc.date()]:
            best[utc.date()] = key
    keep.update(t for _, t in best.values())
    return keep


def prune_options(
    now: datetime | None = None,
    hourly_days: int = OPTIONS_HOURLY_DAYS,
    engine: Engine = default_engine,
) -> dict[str, int]:
    """Delete the snapshots that pick_keepers() drops. Returns snapshot and row counts."""
    now = now or datetime.now(timezone.utc)
    cutoff = hourly_cutoff(now, hourly_days)
    s = options_snapshots.c
    with engine.connect() as conn:
        old = list(conn.scalars(select(func.distinct(s.snapshot_at)).where(s.snapshot_at < cutoff)))
    drop = sorted(set(old) - pick_keepers(old, cutoff))

    rows = 0
    for i in range(0, len(drop), 50):  # small transactions, ~50k rows at most
        with engine.begin() as conn:
            rows += conn.execute(delete(options_snapshots).where(s.snapshot_at.in_(drop[i : i + 50]))).rowcount
    result = {"snapshots_deleted": len(drop), "rows_deleted": rows, "snapshots_kept_daily": len(old) - len(drop)}
    log.info("retention: options older than %s thinned to 1/day: %s", cutoff.date(), result)
    return result


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(prune_options())
