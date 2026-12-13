"""Read-only endpoints for the Next.js frontend."""

from datetime import date

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select

from chronodesk_backend.db import articles, engine, options_snapshots

router = APIRouter()


@router.get("/stats")
def stats() -> dict:
    """How much data has been collected so far."""
    with engine.connect() as conn:
        n_articles = conn.scalar(select(func.count()).select_from(articles))
        by_source = conn.execute(
            select(articles.c.source, func.count()).group_by(articles.c.source)
        ).all()
        n_snapshots = conn.scalar(select(func.count(func.distinct(options_snapshots.c.snapshot_at))))
        first, last = conn.execute(
            select(func.min(options_snapshots.c.snapshot_at), func.max(options_snapshots.c.snapshot_at))
        ).one()
    return {
        "articles": n_articles,
        "articles_by_source": {s: c for s, c in by_source},
        "options_snapshots": n_snapshots,
        "options_first": first,
        "options_last": last,
    }


@router.get("/news")
def news(limit: int = Query(50, le=200), source: str | None = None) -> list[dict]:
    q = select(
        articles.c.id,
        articles.c.url,
        articles.c.source,
        articles.c.title,
        articles.c.rss_summary,
        articles.c.published_at,
    ).order_by(articles.c.published_at.desc()).limit(limit)
    if source:
        q = q.where(articles.c.source == source)
    with engine.connect() as conn:
        return [dict(r._mapping) for r in conn.execute(q)]


def _latest_snapshot(conn):
    return conn.scalar(select(func.max(options_snapshots.c.snapshot_at)))


@router.get("/options/expiries")
def option_expiries() -> list[dict]:
    """Expiries in the latest snapshot with total OI and put/call ratio."""
    s = options_snapshots.c
    with engine.connect() as conn:
        latest = _latest_snapshot(conn)
        if latest is None:
            return []
        call_oi = func.sum(s.open_interest).filter(s.option_type == "C")
        put_oi = func.sum(s.open_interest).filter(s.option_type == "P")
        rows = conn.execute(
            select(s.expiry, call_oi.label("call_oi"), put_oi.label("put_oi"))
            .where(s.snapshot_at == latest)
            .group_by(s.expiry)
            .order_by(s.expiry)
        ).all()
    return [
        {
            "expiry": r.expiry,
            "call_oi": r.call_oi or 0,
            "put_oi": r.put_oi or 0,
            "put_call_ratio": round((r.put_oi or 0) / r.call_oi, 3) if r.call_oi else None,
        }
        for r in rows
    ]


@router.get("/options/strikes")
def option_strikes(expiry: date) -> dict:
    """OI and volume by strike (Call vs Put) for one expiry, latest snapshot."""
    s = options_snapshots.c
    with engine.connect() as conn:
        latest = _latest_snapshot(conn)
        if latest is None:
            raise HTTPException(404, "no snapshots yet")
        rows = conn.execute(
            select(s.strike, s.option_type, s.open_interest, s.volume, s.underlying_price)
            .where(s.snapshot_at == latest, s.expiry == expiry)
            .order_by(s.strike)
        ).all()
    if not rows:
        raise HTTPException(404, f"no contracts for expiry {expiry}")

    strikes: dict[float, dict] = {}
    for r in rows:
        k = strikes.setdefault(r.strike, {"strike": r.strike, "call_oi": 0, "put_oi": 0, "call_volume": 0, "put_volume": 0})
        side = "call" if r.option_type == "C" else "put"
        k[f"{side}_oi"] = r.open_interest or 0
        k[f"{side}_volume"] = r.volume or 0

    return {
        "snapshot_at": latest,
        "expiry": expiry,
        "underlying_price": rows[0].underlying_price,
        "strikes": list(strikes.values()),
    }
