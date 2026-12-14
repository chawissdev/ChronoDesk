"""Feature 1 collector: read crypto RSS feeds and store new articles.

Polite and sturdy fetching:
- conditional GET (ETag / Last-Modified): an unchanged feed answers 304 and costs nothing
- one retry on 429 / 5xx / network errors, waiting Retry-After (at most MAX_RETRY_WAIT s)
- a page that is not a feed (e.g. a bot-check HTML page with status 200) is an error,
  not "0 new articles", so it shows up in the logs
- a feed that fails FAIL_ALERT runs in a row is logged at ERROR level
"""

import calendar
import email.utils
import logging
import re
import time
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
# CoinDesk answers 429 (rate limit) to a second request within seconds; conditional GET
# and a single delayed retry keep us well below that.

MAX_SUMMARY_CHARS = 600
RETRY_STATUS = {429, 500, 502, 503, 504}
MAX_RETRY_WAIT = 30.0
DEFAULT_RETRY_WAIT = 5.0
FAIL_ALERT = 3
ACCEPT = "application/rss+xml, application/atom+xml, application/xml;q=0.9, text/xml;q=0.9, */*;q=0.1"

# url -> {"etag": ..., "last_modified": ...}; kept in memory for the collector's lifetime.
_validators: dict[str, dict[str, str]] = {}
# source -> failed runs in a row
_failures: dict[str, int] = {}


class FeedError(Exception):
    """The feed could not be read; the message says why (status code, not a feed, ...)."""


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


def retry_wait(resp: httpx.Response) -> float:
    """Seconds to wait before the retry: Retry-After (seconds or HTTP date), capped."""
    value = resp.headers.get("Retry-After", "").strip()
    wait = DEFAULT_RETRY_WAIT
    if value.isdigit():
        wait = float(value)
    elif value:
        try:
            when = email.utils.parsedate_to_datetime(value)
            wait = (when - datetime.now(timezone.utc)).total_seconds()
        except (TypeError, ValueError):
            pass
    return max(0.0, min(wait, MAX_RETRY_WAIT))


def _get(client: httpx.Client, url: str, sleep=time.sleep) -> httpx.Response:
    headers = {"Accept": ACCEPT}
    cached = _validators.get(url, {})
    if cached.get("etag"):
        headers["If-None-Match"] = cached["etag"]
    if cached.get("last_modified"):
        headers["If-Modified-Since"] = cached["last_modified"]
    for attempt in (1, 2):
        try:
            resp = client.get(url, headers=headers)
        except httpx.TransportError as exc:
            if attempt == 2:
                raise FeedError(f"network error: {exc!r}") from exc
            sleep(DEFAULT_RETRY_WAIT)
            continue
        if resp.status_code in RETRY_STATUS and attempt == 1:
            sleep(retry_wait(resp))
            continue
        return resp
    raise AssertionError("unreachable")


def fetch_feed(client: httpx.Client, source: str, url: str, sleep=time.sleep) -> tuple[list[dict], dict[str, str]]:
    """-> (rows, validators to remember once the rows are saved). 304 -> ([], {})."""
    resp = _get(client, url, sleep)
    if resp.status_code == 304:
        return [], {}
    if resp.status_code >= 400:
        raise FeedError(f"HTTP {resp.status_code}")
    parsed = feedparser.parse(resp.content)
    if not parsed.entries and (parsed.bozo or not parsed.get("version")):
        kind = resp.headers.get("content-type", "?").split(";")[0]
        raise FeedError(f"HTTP {resp.status_code} but not a feed ({kind}, {len(resp.content)} bytes)")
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
    validators = {k: v for k, v in (("etag", resp.headers.get("ETag")), ("last_modified", resp.headers.get("Last-Modified"))) if v}
    return rows, validators


def _note_failure(source: str, exc: Exception) -> None:
    n = _failures[source] = _failures.get(source, 0) + 1
    if n >= FAIL_ALERT:
        log.error("news: %s failed %d runs in a row: %s", source, n, exc)
    else:
        log.warning("news: %s failed: %s", source, exc)


def collect_news() -> dict[str, int]:
    """Fetch every feed once. Returns new-article counts per source (-1 = failed)."""
    result: dict[str, int] = {}
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=20, follow_redirects=True) as client:
        for source, url in FEEDS.items():
            try:
                rows, validators = fetch_feed(client, source, url)
                if rows:
                    stmt = (
                        insert(articles)
                        .values(rows)
                        .on_conflict_do_nothing(index_elements=["url"])
                        .returning(articles.c.id)  # rowcount is unreliable here; count returned ids
                    )
                    with engine.begin() as conn:
                        result[source] = len(conn.execute(stmt).all())
                else:
                    result[source] = 0
            except Exception as exc:  # one broken feed must not stop the others
                _note_failure(source, exc)
                result[source] = -1
                continue
            if validators:  # only after the rows are safely stored
                _validators[url] = validators
            if _failures.pop(source, 0) >= FAIL_ALERT:
                log.info("news: %s is back", source)
    log.info("news: new articles %s", result)
    return result
