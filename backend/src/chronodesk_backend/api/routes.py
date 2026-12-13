"""Read-only endpoints for the Next.js frontend."""

from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select

from chronodesk_backend.db import articles, engine, options_snapshots

router = APIRouter()


@router.get("/stats")
def stats() -> dict:
    """How much data has been collected so far."""
    with engine.connect() as conn:
        n_articles = conn.scalar(select(func.count()).select_from(articles))
        n_tagged, n_translated, n_stories = conn.execute(
            select(
                func.count(articles.c.enriched_at),
                func.count(articles.c.translated_at),
                func.count(func.distinct(articles.c.cluster_id)),
            )
        ).one()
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
        "articles_tagged": n_tagged,
        "articles_translated": n_translated,
        "stories": n_stories,
        "options_snapshots": n_snapshots,
        "options_first": first,
        "options_last": last,
    }


Sentiment = Literal["bullish", "bearish", "neutral"]

# What the site may show: our own AI summary and a link, never the publisher's text.
_NEWS_COLUMNS = (
    articles.c.id,
    articles.c.url,
    articles.c.source,
    articles.c.title,
    articles.c.title_th,
    articles.c.summary,
    articles.c.summary_th,
    articles.c.coins,
    articles.c.sentiment,
    articles.c.event_type,
    articles.c.cluster_id,
    articles.c.published_at,
)
_story_key = func.coalesce(articles.c.cluster_id, articles.c.id)


def group_stories(rows: list[dict]) -> list[dict]:
    """Turn article rows into story cards: one card per cluster, newest story first.

    The lead article is the earliest one that has an AI summary (the first report).
    """
    clusters: dict[int, list[dict]] = {}
    for r in rows:
        clusters.setdefault(r["cluster_id"] or r["id"], []).append(r)

    stories = []
    for key, members in clusters.items():
        members.sort(key=lambda m: m["published_at"])
        lead = next((m for m in members if m["summary"]), members[0])
        coins: list[str] = []
        for m in members:
            coins += [c for c in (m["coins"] or []) if c not in coins]
        sources: dict[str, dict] = {}
        for m in members:  # one link per publisher, earliest article
            sources.setdefault(
                m["source"],
                {"source": m["source"], "url": m["url"], "published_at": m["published_at"]},
            )
        stories.append(
            {
                "id": key,
                "title": lead["title"],
                "title_th": lead["title_th"],
                "summary": lead["summary"],
                "summary_th": lead["summary_th"],
                "url": lead["url"],
                "coins": coins,
                "sentiment": lead["sentiment"],
                "event_type": lead["event_type"],
                "published_at": members[0]["published_at"],
                "updated_at": members[-1]["published_at"],
                "sources": list(sources.values()),
                "source_count": len(sources),
                "article_count": len(members),
            }
        )
    stories.sort(key=lambda s: s["published_at"], reverse=True)
    return stories


@router.get("/news")
def news(
    hours: int = Query(24, ge=1, le=24 * 30, description="Time window, counted back from now"),
    coin: str | None = Query(None, description="Ticker, e.g. BTC"),
    sentiment: Sentiment | None = None,
    event_type: str | None = None,
    source: str | None = None,
    limit: int = Query(50, ge=1, le=200),
) -> list[dict]:
    """News stories (duplicate articles grouped) matching the filters, newest first."""
    a = articles.c
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    match = select(_story_key.label("key"), func.max(a.published_at).label("latest")).where(
        a.published_at >= since
    )
    if coin:
        match = match.where(a.coins.contains([coin.upper()]))
    if sentiment:
        match = match.where(a.sentiment == sentiment)
    if event_type:
        match = match.where(a.event_type == event_type)
    if source:
        match = match.where(a.source == source)
    match = match.group_by(_story_key).order_by(func.max(a.published_at).desc()).limit(limit)

    with engine.connect() as conn:
        keys = [r.key for r in conn.execute(match)]
        if not keys:
            return []
        rows = conn.execute(select(*_NEWS_COLUMNS).where(_story_key.in_(keys))).all()
    return group_stories([dict(r._mapping) for r in rows])


@router.get("/news/coins")
def news_coins(hours: int = Query(24, ge=1, le=24 * 30), limit: int = Query(12, le=50)) -> list[dict]:
    """Most-mentioned coins in the window, for the filter buttons."""
    a = articles.c
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    coin = func.unnest(a.coins).label("coin")
    sub = select(coin).where(a.published_at >= since).subquery()
    q = (
        select(sub.c.coin, func.count().label("count"))
        .group_by(sub.c.coin)
        .order_by(func.count().desc(), sub.c.coin)
        .limit(limit)
    )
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
