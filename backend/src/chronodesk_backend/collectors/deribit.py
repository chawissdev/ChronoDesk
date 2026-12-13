"""Feature 2 collector: hourly snapshot of every BTC option on Deribit.

Deribit's free public API only returns the current state, so these snapshots
are the project's own history. Keep the collector running.
"""

import logging
from datetime import date, datetime, timezone

import httpx
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from chronodesk_backend.config import USER_AGENT
from chronodesk_backend.db import engine, options_snapshots

log = logging.getLogger(__name__)

API = "https://www.deribit.com/api/v2/public/get_book_summary_by_currency"

MONTHS = {
    m: i
    for i, m in enumerate(
        ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"],
        start=1,
    )
}


def parse_instrument(name: str) -> tuple[date, float, str]:
    """'BTC-27DEC26-100000-C' -> (2026-12-27, 100000.0, 'C')."""
    _, expiry, strike, kind = name.split("-")
    day, mon, year = int(expiry[:-5]), MONTHS[expiry[-5:-2]], 2000 + int(expiry[-2:])
    return date(year, mon, day), float(strike), kind


def minutes_since_last_snapshot(currency: str = "BTC") -> float | None:
    """Age of the newest stored snapshot in minutes, or None if there is none."""
    with engine.connect() as conn:
        last = conn.execute(
            select(func.max(options_snapshots.c.snapshot_at)).where(
                options_snapshots.c.currency == currency
            )
        ).scalar()
    if last is None:
        return None
    return (datetime.now(timezone.utc) - last).total_seconds() / 60


def collect_options(currency: str = "BTC") -> int:
    """Store one snapshot. Returns the number of contracts saved."""
    snapshot_at = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=30) as client:
        resp = client.get(API, params={"currency": currency, "kind": "option"})
        resp.raise_for_status()
        items = resp.json()["result"]

    rows = []
    for it in items:
        try:
            expiry, strike, kind = parse_instrument(it["instrument_name"])
        except (ValueError, KeyError):
            log.warning("options: cannot parse %s", it.get("instrument_name"))
            continue
        rows.append(
            {
                "snapshot_at": snapshot_at,
                "instrument_name": it["instrument_name"],
                "currency": currency,
                "expiry": expiry,
                "strike": strike,
                "option_type": kind,
                "open_interest": it.get("open_interest"),
                "volume": it.get("volume"),
                "volume_usd": it.get("volume_usd"),
                "mark_price": it.get("mark_price"),
                "mark_iv": it.get("mark_iv"),
                "bid_price": it.get("bid_price"),
                "ask_price": it.get("ask_price"),
                "underlying_price": it.get("underlying_price"),
            }
        )

    if rows:
        stmt = insert(options_snapshots).values(rows).on_conflict_do_nothing(
            constraint="uq_snapshot_instrument"
        )
        with engine.begin() as conn:
            conn.execute(stmt)
    log.info("options: saved %d %s contracts at %s", len(rows), currency, snapshot_at)
    return len(rows)
