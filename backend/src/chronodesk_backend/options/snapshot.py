"""Read one options snapshot from Postgres and summarise it.

Shared by the /api/options endpoints (latest snapshot) and the daily brief
(the snapshot at or before 07:00 Bangkok on that day). The maths lives in analytics.py.
"""

from datetime import date, datetime, timedelta

from sqlalchemy import func, select

from chronodesk_backend.db import options_snapshots
from chronodesk_backend.options import analytics

OPTION_COLUMNS = (
    options_snapshots.c.expiry,
    options_snapshots.c.strike,
    options_snapshots.c.option_type,
    options_snapshots.c.open_interest,
    options_snapshots.c.volume,
    options_snapshots.c.mark_iv,
    options_snapshots.c.underlying_price,
)


def snapshot_at_or_before(conn, as_of: datetime | None = None) -> datetime | None:
    """Time of the newest snapshot (no later than `as_of`, if given)."""
    q = select(func.max(options_snapshots.c.snapshot_at))
    if as_of is not None:
        q = q.where(options_snapshots.c.snapshot_at <= as_of)
    return conn.scalar(q)


def baseline(conn, latest: datetime) -> datetime | None:
    """The snapshot to compare with: ~24h before `latest` (see analytics.pick_baseline).

    Reads only the ~26 hours of snapshot times before `latest` plus the very first one.
    """
    s = options_snapshots.c
    times = list(
        conn.scalars(
            select(func.distinct(s.snapshot_at)).where(
                s.snapshot_at >= latest - timedelta(hours=26), s.snapshot_at <= latest
            )
        )
    )
    times.append(conn.scalar(select(func.min(s.snapshot_at))))
    return analytics.pick_baseline([t for t in times if t is not None], latest)


def option_rows(conn, at: datetime, expiry: date | None = None) -> list[dict]:
    """Every contract (or one expiry's contracts) in the snapshot taken at `at`."""
    s = options_snapshots.c
    q = select(*OPTION_COLUMNS).where(s.snapshot_at == at)
    if expiry is not None:
        q = q.where(s.expiry == expiry)
    return [dict(r._mapping) for r in conn.execute(q)]


def by_expiry(rows: list[dict]) -> dict[date, list[dict]]:
    out: dict[date, list[dict]] = {}
    for r in rows:
        out.setdefault(r["expiry"], []).append(r)
    return dict(sorted(out.items()))


def summarize_expiry(expiry: date, rows: list[dict], at: datetime) -> dict:
    """Headline numbers for one expiry from its rows in one snapshot."""
    underlying = sum(r["underlying_price"] or 0 for r in rows) / len(rows)
    table = analytics.strike_table(rows)
    call_oi = sum(k["call_oi"] for k in table)
    put_oi = sum(k["put_oi"] for k in table)
    return {
        "expiry": expiry,
        "days_to_expiry": round(analytics.days_to_expiry(expiry, at), 2),
        "underlying_price": round(underlying, 2),
        "call_oi": round(call_oi, 1),
        "put_oi": round(put_oi, 1),
        "put_call_ratio": analytics.put_call_ratio(put_oi, call_oi),
        "oi_usd": round((call_oi + put_oi) * underlying),
        "call_volume": round(sum(k["call_volume"] for k in table), 1),
        "put_volume": round(sum(k["put_volume"] for k in table), 1),
        "max_pain": analytics.max_pain(table),
        "atm_iv": analytics.atm_iv(analytics.smile(rows, underlying), underlying),
    }


def oi_totals(rows: list[dict]) -> tuple[float, float]:
    call = sum(r["open_interest"] or 0 for r in rows if r["option_type"] == "C")
    put = sum(r["open_interest"] or 0 for r in rows if r["option_type"] == "P")
    return call, put


def market_summary(conn, at: datetime) -> dict:
    """Whole-market numbers for the snapshot at `at`, the change since ~24h before it,
    and every expiry's headline numbers."""
    rows = option_rows(conn, at)
    base_at = baseline(conn, at)
    base_rows = option_rows(conn, base_at) if base_at else []

    expiries = [summarize_expiry(e, rs, at) for e, rs in by_expiry(rows).items()]
    call_oi, put_oi = oi_totals(rows)
    call_vol = sum(e["call_volume"] for e in expiries)
    put_vol = sum(e["put_volume"] for e in expiries)
    base_call, base_put = oi_totals(base_rows)
    base_spot = None
    if base_rows:  # nearest expiry of the baseline snapshot, like "spot" below
        first_expiry, first_rows = next(iter(by_expiry(base_rows).items()))
        base_spot = summarize_expiry(first_expiry, first_rows, base_at)["underlying_price"]
    return {
        "snapshot_at": at,
        "spot": expiries[0]["underlying_price"] if expiries else None,  # nearest expiry tracks the index closely
        "call_oi": round(call_oi, 1),
        "put_oi": round(put_oi, 1),
        "put_call_ratio": analytics.put_call_ratio(put_oi, call_oi),
        "oi_usd": sum(e["oi_usd"] for e in expiries),
        "call_volume": round(call_vol, 1),
        "put_volume": round(put_vol, 1),
        "volume_put_call_ratio": analytics.put_call_ratio(put_vol, call_vol),
        "baseline_at": base_at,
        "baseline_spot": base_spot,
        "baseline_put_call_ratio": analytics.put_call_ratio(base_put, base_call) if base_at else None,
        "call_oi_change": round(call_oi - base_call, 1) if base_at else None,
        "put_oi_change": round(put_oi - base_put, 1) if base_at else None,
        "contracts": len(rows),
        "expiries": expiries,
    }
