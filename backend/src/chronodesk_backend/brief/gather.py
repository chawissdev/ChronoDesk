"""Collect what the brief is written from: news stories, an options snapshot and
dated facts from the knowledge graph. Each part may be missing; the brief says so.
"""

import logging
from datetime import datetime

from sqlalchemy import func, select

from chronodesk_backend.api.routes import _NEWS_COLUMNS, group_stories
from chronodesk_backend.db import articles, engine, options_snapshots
from chronodesk_backend.options import snapshot

log = logging.getLogger(__name__)


def news_in_window(start: datetime, end: datetime) -> tuple[list[dict], dict]:
    """Stories (duplicates grouped) published in [start, end), each with the ids of its
    articles, plus counts for the brief's "by the numbers" line."""
    a = articles.c
    with engine.connect() as conn:
        rows = [
            dict(r._mapping)
            for r in conn.execute(
                select(*_NEWS_COLUMNS).where(a.published_at >= start, a.published_at < end)
            )
        ]
    stories = group_stories(rows)
    members: dict[int, list[int]] = {}
    for r in rows:
        members.setdefault(r["cluster_id"] or r["id"], []).append(r["id"])
    for s in stories:
        s["article_ids"] = sorted(members.get(s["id"], []))
    by_source: dict[str, int] = {}
    by_event: dict[str, int] = {}
    for r in rows:
        by_source[r["source"]] = by_source.get(r["source"], 0) + 1
        if r["event_type"]:
            by_event[r["event_type"]] = by_event.get(r["event_type"], 0) + 1
    stats = {
        "articles": len(rows),
        "stories": len(stories),
        "waiting_for_ai": sum(1 for r in rows if not r["summary"]),
        "by_source": dict(sorted(by_source.items(), key=lambda kv: -kv[1])),
        "by_event": dict(sorted(by_event.items(), key=lambda kv: -kv[1])),
    }
    return stories, stats


def options_at(start: datetime, end: datetime) -> dict | None:
    """Market numbers from the newest snapshot taken inside the window, compared with
    ~24 hours earlier (or the oldest snapshot while history is shorter). None if no
    snapshot was taken in the window."""
    s = options_snapshots.c
    with engine.connect() as conn:
        at = snapshot.snapshot_at_or_before(conn, end)
        if at is None or at < start:
            return None
        market = snapshot.market_summary(conn, at)
        in_window = conn.scalar(
            select(func.count(func.distinct(s.snapshot_at))).where(s.snapshot_at >= start, s.snapshot_at <= end)
        )
    if not market["expiries"]:
        return None
    upcoming = [e for e in market["expiries"] if e["days_to_expiry"] > 0]
    nearest = upcoming[0] if upcoming else None
    biggest = max(upcoming, key=lambda e: e["oi_usd"]) if upcoming else None
    spot, base = market["spot"], market["baseline_spot"]
    return {
        "snapshot_at": market["snapshot_at"],
        "baseline_at": market["baseline_at"],
        "snapshots_in_window": in_window,
        "spot": spot,
        "baseline_spot": base,
        "spot_change_pct": round((spot - base) / base * 100, 2) if spot and base else None,
        "put_call_ratio": market["put_call_ratio"],
        "baseline_put_call_ratio": market["baseline_put_call_ratio"],
        "volume_put_call_ratio": market["volume_put_call_ratio"],
        "call_oi": market["call_oi"],
        "put_oi": market["put_oi"],
        "call_oi_change": market["call_oi_change"],
        "put_oi_change": market["put_oi_change"],
        "oi_usd": market["oi_usd"],
        "nearest": _expiry_view(nearest),
        "biggest": _expiry_view(biggest) if biggest and biggest is not nearest else None,
    }


def _expiry_view(e: dict | None) -> dict | None:
    if e is None:
        return None
    keep = ("expiry", "days_to_expiry", "max_pain", "atm_iv", "put_call_ratio", "oi_usd", "underlying_price")
    return {k: e[k] for k in keep}


def graph_facts(article_ids: list[int], limit: int) -> list[dict]:
    """Dated facts the chosen articles state, oldest first. [] if Neo4j is down."""
    if not article_ids:
        return []
    try:
        from chronodesk_backend.graph.store import neo4j_available, run

        if not neo4j_available():
            log.info("brief: Neo4j is not reachable, no facts from the graph")
            return []
        return run(
            """
            MATCH (a:Article)-[:STATES]->(f:Fact) WHERE a.id IN $ids
            RETURN a.id AS article_id, f.text AS text, toString(date(f.at)) AS date
            ORDER BY f.at LIMIT $limit
            """,
            ids=article_ids, limit=limit,
        )  # fmt: skip
    except Exception:  # the graph is optional for the brief
        log.exception("brief: reading facts from Neo4j failed")
        return []


def entity_names(article_ids: list[int]) -> list[str]:
    """Company and product names the graph step found in these articles, plus their coin
    tickers. The Thai translation keeps them in English ("Ledger" must not become a Thai
    word). People and places are left out: Thai normally spells them in Thai script
    (Donald Trump -> โดนัลด์ ทรัมป์), which is not an error."""
    if not article_ids:
        return []
    a = articles.c
    with engine.connect() as conn:
        rows = conn.execute(select(a.entities, a.coins).where(a.id.in_(article_ids))).all()
    names: dict[str, str] = {}
    for r in rows:
        for e in r.entities or []:
            if e.get("name") and e.get("type") not in ("person", "place"):
                names.setdefault(e["name"].lower(), e["name"])
        for c in r.coins or []:
            names.setdefault(c.lower(), c)
    return sorted(names.values(), key=len, reverse=True)
