"""Pure parts of the brief: the time window and which stories make the cut.

The ranking is a plain formula, not an LLM, so it is fast, repeatable and testable.
"""

import math
from datetime import date, datetime, time, timedelta, timezone

from chronodesk_backend.brief.numbers import find_numbers

BKK = timezone(timedelta(hours=7))

# How much each kind of news matters for a market brief.
EVENT_WEIGHT: dict[str, float] = {
    "hack": 1.5, "regulation": 1.5, "etf": 1.5, "macro": 1.5,
    "market": 1.0, "defi": 1.0, "adoption": 0.75, "listing": 0.5, "other": 0.0,
}  # fmt: skip
MAJOR_COINS = {"BTC", "ETH"}
MAX_PER_EVENT = 2  # variety: at most this many stories of one event type


def brief_day(now: datetime) -> date:
    """The Bangkok calendar day of `now`: the brief a reader expects to see."""
    return now.astimezone(BKK).date()


def brief_window(day: date, now: datetime, hour_bkk: int = 7) -> tuple[datetime, datetime, bool]:
    """[start, end) in UTC for the brief of `day`: the 24 hours up to `hour_bkk` that
    morning. Before that hour the window stops at `now` and is not complete yet."""
    full_end = datetime.combine(day, time(hour_bkk), BKK).astimezone(timezone.utc)
    start = full_end - timedelta(hours=24)
    complete = now >= full_end
    return start, (full_end if complete else max(now, start)), complete


def story_score(story: dict, start: datetime, end: datetime) -> float:
    """More publishers, more articles, weightier event types, BTC/ETH, a clear market
    mood, concrete numbers and recency all push a story up."""
    span = max((end - start).total_seconds(), 1)
    last = story.get("updated_at") or story["published_at"]
    recency = min(max((last - start).total_seconds() / span, 0), 1)
    return round(
        2.0 * (story.get("source_count", 1) - 1)
        + 0.5 * math.log1p(story.get("article_count", 1) - 1)
        + EVENT_WEIGHT.get(story.get("event_type") or "other", 0.0)
        + (1.0 if MAJOR_COINS & set(story.get("coins") or []) else 0.0)
        + (0.5 if story.get("sentiment") in ("bullish", "bearish") else 0.0)
        + (0.5 if find_numbers(story.get("summary") or "") else 0.0)
        + 0.5 * recency,
        3,
    )


def select_top(stories: list[dict], start: datetime, end: datetime, n: int = 5) -> list[dict]:
    """Best `n` stories that have an AI summary, at most MAX_PER_EVENT per event type.
    Each returned story gets its `score`."""
    scored = [{**s, "score": story_score(s, start, end)} for s in stories if s.get("summary")]
    scored.sort(key=lambda s: (-s["score"], -s["published_at"].timestamp(), s["id"]))
    out: list[dict] = []
    per_event: dict[str, int] = {}
    for s in scored:
        kind = s.get("event_type") or "other"
        if per_event.get(kind, 0) >= MAX_PER_EVENT:
            continue
        per_event[kind] = per_event.get(kind, 0) + 1
        out.append(s)
        if len(out) == n:
            break
    return out
