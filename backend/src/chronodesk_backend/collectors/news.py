"""Feature 1 collector: read crypto RSS feeds and store new articles."""

import calendar
import logging
import re
from datetime import datetime, timezone

import feedparser
import httpx
from sqlalchemy.dialects.postgresql import insert

from chronodesk_backend.config import USER_AGENT
from chronodesk_backend.db import articles, engine

log = logging.getLogger(__name__)

FEEDS: dict[str, str] = {
    "CoinDesk": "https://www.coindesk.com/arc/outboundfeeds/rss/",
    "Cointelegraph": "https://cointelegraph.com/rss",
    "The Block": "https://www.theblock.co/rss.xml",
    "Decrypt": "https://decrypt.co/feed",
}
# CoinDesk sometimes answers 429 (rate limit); the next run simply tries again.

MAX_SUMMARY_CHARS = 600


def _published_at(entry) -> datetime:
    """Entry time in UTC. Falls back to 'now' when a feed gives no date."""
    parsed = entry.get("published_parsed") or entry.get("updated_parsed")
    if parsed:
        return datetime.fromtimestamp(calendar.timegm(parsed), tz=timezone.utc)
    return datetime.now(timezone.utc)


def _clean_summary(entry) -> str | None:
    text = entry.get("summary")
    if not text:
        return None
    # Strip HTML tags quickly; enrichment will write a proper summary later.
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:MAX_SUMMARY_CHARS] or None


def fetch_feed(client: httpx.Client, source: str, url: str) -> list[dict]:
    resp = client.get(url)
    resp.raise_for_status()
    parsed = feedparser.parse(resp.content)
    rows = []
    for entry in parsed.entries:
        link = entry.get("link")
        title = entry.get("title")
        if not link or not title:
            continue
        rows.append(
            {
                "url": link.split("?")[0],
                "source": source,
                "title": title.strip(),
                "rss_summary": _clean_summary(entry),
                "published_at": _published_at(entry),
            }
        )
    return rows


def collect_news() -> dict[str, int]:
    """Fetch every feed once. Returns new-article counts per source (-1 = failed)."""
    result: dict[str, int] = {}
    with httpx.Client(
        headers={"User-Agent": USER_AGENT}, timeout=20, follow_redirects=True
    ) as client:
        for source, url in FEEDS.items():
            try:
                rows = fetch_feed(client, source, url)
            except Exception as exc:  # one broken feed must not stop the others
                log.warning("news: %s failed: %s", source, exc)
                result[source] = -1
                continue
            if not rows:
                result[source] = 0
                continue
            stmt = (
                insert(articles)
                .values(rows)
                .on_conflict_do_nothing(index_elements=["url"])
                .returning(articles.c.id)  # rowcount is unreliable here; count returned ids
            )
            with engine.begin() as conn:
                result[source] = len(conn.execute(stmt).all())
    log.info("news: new articles %s", result)
    return result
