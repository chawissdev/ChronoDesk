"""Read-only endpoints for the Next.js frontend."""

from datetime import date, datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from chronodesk_backend.db import articles, engine, options_snapshots
from chronodesk_backend.options import analytics, snapshot
from chronodesk_backend.options.snapshot import summarize_expiry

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


def _latest_snapshot(conn) -> datetime | None:
    return snapshot.snapshot_at_or_before(conn)


_OPTION_COLUMNS = snapshot.OPTION_COLUMNS
_baseline = snapshot.baseline
_option_rows = snapshot.option_rows
_by_expiry = snapshot.by_expiry


@router.get("/options/expiries")
def option_expiries() -> list[dict]:
    """Every expiry in the latest snapshot: OI, put/call ratio, max pain, ATM IV."""
    with engine.connect() as conn:
        latest = _latest_snapshot(conn)
        if latest is None:
            return []
        rows = _option_rows(conn, latest)
    return [summarize_expiry(e, rs, latest) for e, rs in _by_expiry(rows).items()]


@router.get("/options/summary")
def option_summary() -> dict:
    """Whole-market numbers for the latest snapshot, and the change since ~24h ago."""
    with engine.connect() as conn:
        latest = _latest_snapshot(conn)
        if latest is None:
            raise HTTPException(404, "no snapshots yet")
        n_snapshots, first = conn.execute(
            select(
                func.count(func.distinct(options_snapshots.c.snapshot_at)),
                func.min(options_snapshots.c.snapshot_at),
            )
        ).one()
        market = snapshot.market_summary(conn, latest)
    keep = ("snapshot_at", "spot", "call_oi", "put_oi", "put_call_ratio", "oi_usd", "call_volume",
            "put_volume", "volume_put_call_ratio", "baseline_at", "call_oi_change", "put_oi_change")  # fmt: skip
    return {
        **{k: market[k] for k in keep},
        "snapshots": n_snapshots,
        "first_snapshot_at": first,
        "contracts": market["contracts"],
    }


@router.get("/options/strikes")
def option_strikes(expiry: date) -> dict:
    """One expiry, latest snapshot: OI, volume, IV and OI change by strike, plus max pain."""
    with engine.connect() as conn:
        latest = _latest_snapshot(conn)
        if latest is None:
            raise HTTPException(404, "no snapshots yet")
        rows = _option_rows(conn, latest, expiry)
        if not rows:
            raise HTTPException(404, f"no contracts for expiry {expiry}")
        baseline = _baseline(conn, latest)
        base_rows = _option_rows(conn, baseline, expiry) if baseline else []

    head = summarize_expiry(expiry, rows, latest)
    underlying = head["underlying_price"]
    table = analytics.strike_table(rows)
    before = {k["strike"]: k for k in analytics.strike_table(base_rows)}
    iv = {p["strike"]: p for p in analytics.smile(rows, underlying)}
    pain = {p["strike"]: p["payout_usd"] for p in analytics.pain_curve(table)}
    for k in table:
        old = before.get(k["strike"])
        k["call_oi_change"] = round(k["call_oi"] - old["call_oi"], 1) if old else None
        k["put_oi_change"] = round(k["put_oi"] - old["put_oi"], 1) if old else None
        smile_point = iv.get(k["strike"], {})
        k["call_iv"] = smile_point.get("call_iv")
        k["put_iv"] = smile_point.get("put_iv")
        k["iv"] = smile_point.get("iv")
        k["payout_usd"] = round(pain[k["strike"]])

    return {"snapshot_at": latest, "baseline_at": baseline, **head, "strikes": table}


@router.get("/options/history")
def option_history(
    expiry: date | None = Query(None, description="One expiry; leave out for all expiries"),
    days: int = Query(7, ge=1, le=90),
) -> list[dict]:
    """One point per snapshot: OI, put/call ratio and price (and max pain, ATM IV per expiry)."""
    s = options_snapshots.c
    since = datetime.now(timezone.utc) - timedelta(days=days)

    if expiry is not None:  # ~100 contracts per snapshot: compute in Python
        q = select(s.snapshot_at, *_OPTION_COLUMNS).where(s.snapshot_at >= since, s.expiry == expiry)
        with engine.connect() as conn:
            rows = [dict(r._mapping) for r in conn.execute(q)]
        snaps: dict[datetime, list[dict]] = {}
        for r in rows:
            snaps.setdefault(r["snapshot_at"], []).append(r)
        points = []
        for at, rs in sorted(snaps.items()):
            head = summarize_expiry(expiry, rs, at)
            points.append(
                {
                    "snapshot_at": at,
                    "price": head["underlying_price"],
                    **{f: head[f] for f in ("call_oi", "put_oi", "put_call_ratio", "max_pain", "atm_iv")},
                }
            )
        return points

    # All expiries: ~1,000 contracts per snapshot, so let Postgres add them up.
    q = (
        select(
            s.snapshot_at,
            s.expiry,
            func.coalesce(func.sum(s.open_interest).filter(s.option_type == "C"), 0).label("call_oi"),
            func.coalesce(func.sum(s.open_interest).filter(s.option_type == "P"), 0).label("put_oi"),
            func.avg(s.underlying_price).label("price"),
        )
        .where(s.snapshot_at >= since)
        .group_by(s.snapshot_at, s.expiry)
        .order_by(s.snapshot_at, s.expiry)
    )
    with engine.connect() as conn:
        rows = conn.execute(q).all()
    points: list[dict] = []
    for r in rows:
        if not points or points[-1]["snapshot_at"] != r.snapshot_at:
            # first row of a snapshot is its nearest expiry: use its price as spot
            points.append({"snapshot_at": r.snapshot_at, "price": round(r.price, 2), "call_oi": 0.0, "put_oi": 0.0})
        points[-1]["call_oi"] += r.call_oi
        points[-1]["put_oi"] += r.put_oi
    for p in points:
        p["put_call_ratio"] = analytics.put_call_ratio(p["put_oi"], p["call_oi"])
        p["call_oi"], p["put_oi"] = round(p["call_oi"], 1), round(p["put_oi"], 1)
    return points


# --- Feature 3: Ask --------------------------------------------------------------


class AskWindow(BaseModel):
    start: datetime | None = None
    end: datetime | None = None


class AskTurn(BaseModel):
    question: str = Field(max_length=500)
    answer: str = Field("", max_length=4000)
    window: AskWindow | None = None


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)
    lang: Literal["en", "th"] = "en"
    mode: Literal["graph", "time", "vanilla"] = "graph"
    time_from: date | None = Field(None, description="Optional start day (Asia/Bangkok); overrides the question")
    time_to: date | None = Field(None, description="Optional last day, included")
    history: list[AskTurn] = Field(
        default_factory=list, max_length=10,
        description="Optional earlier turns of this chat, oldest first, so follow-ups work (the last 3 are used)",
    )  # fmt: skip


def _ask_backends_up() -> None:
    from chronodesk_backend.graph.store import neo4j_available
    from chronodesk_backend.llm import ollama_available

    if not ollama_available():
        raise HTTPException(503, "The local AI model (Ollama) is not running.")
    if not neo4j_available():
        raise HTTPException(503, "The knowledge graph (Neo4j) is not running.")


@router.post("/ask")
def ask_question(req: AskRequest) -> dict:
    """Answer a question about the news in a time window, citing titles and links."""
    from chronodesk_backend.agents.ask import ask

    if req.time_from and req.time_to and req.time_from > req.time_to:
        raise HTTPException(422, "time_from must be on or before time_to")
    _ask_backends_up()
    history = [
        {
            "question": t.question,
            "answer": t.answer,
            "window": {
                "start": t.window.start.isoformat() if t.window and t.window.start else None,
                "end": t.window.end.isoformat() if t.window and t.window.end else None,
            },
        }
        for t in req.history
    ]
    return ask(
        req.question, lang=req.lang, mode=req.mode, time_from=req.time_from, time_to=req.time_to, history=history
    )


@router.get("/graph/stats")
def graph_stats() -> dict:
    """Size of the knowledge graph in Neo4j."""
    from chronodesk_backend.graph.store import graph_stats as stats_
    from chronodesk_backend.graph.store import neo4j_available

    if not neo4j_available():
        raise HTTPException(503, "The knowledge graph (Neo4j) is not running.")
    return stats_()


# --- Feature 4: Brief -----------------------------------------------------------


@router.get("/brief/latest")
def brief_latest() -> dict:
    """The newest market brief."""
    from chronodesk_backend.brief.store import latest

    brief = latest()
    if brief is None:
        raise HTTPException(404, "no brief yet")
    return brief


@router.get("/brief/{day}")
def brief_by_date(day: date) -> dict:
    """The brief of one Bangkok day (YYYY-MM-DD)."""
    from chronodesk_backend.brief.store import get

    brief = get(day)
    if brief is None:
        raise HTTPException(404, f"no brief for {day}")
    return brief


@router.get("/briefs")
def briefs_list(limit: int = Query(30, ge=1, le=366)) -> list[dict]:
    """Archive: date, status and headline of past briefs, newest first."""
    from chronodesk_backend.brief.store import list_briefs

    return list_briefs(limit)


class BriefRequest(BaseModel):
    day: date | None = Field(None, description="Bangkok day (YYYY-MM-DD); default today")
    force: bool = Field(True, description="Rewrite even if that day is already complete")


@router.post("/brief/generate")
def brief_generate(req: BriefRequest) -> dict:
    """Write a brief now (takes about a minute with the local models). Works without
    Ollama too, with plain template text."""
    from chronodesk_backend.brief.select import brief_day
    from chronodesk_backend.brief.store import BriefBusy, generate, get

    day = req.day or brief_day(datetime.now(timezone.utc))
    if day > brief_day(datetime.now(timezone.utc)):
        raise HTTPException(422, "date is in the future")
    try:
        brief = generate(day, force=req.force)
    except BriefBusy as e:
        raise HTTPException(409, str(e)) from e
    return brief or get(day)
