"""Save and read briefs: one row per Bangkok day, kept forever.

generate() runs the LangGraph workflow (agents/brief.py) and upserts the result,
so running a day again replaces it instead of adding a second row.
ensure_brief() is what the collector calls: it writes today's brief once 07:00
Bangkok has passed, and tries again later if the first run was early, or ran
while Ollama was off.

CLI:  uv run chronodesk-brief                      # today (Bangkok), skip if already complete
      uv run chronodesk-brief --date 2026-12-12    # a past day
      uv run chronodesk-brief --force              # write it again anyway
"""

import json
import logging
import threading
import time
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from chronodesk_backend.brief.select import brief_day, brief_window
from chronodesk_backend.config import BRIEF_HOUR_BKK
from chronodesk_backend.db import briefs, engine

log = logging.getLogger("chronodesk.brief")

MAX_ATTEMPTS = 6  # automatic retries per day (manual runs are not limited)
_lock = threading.Lock()  # one brief at a time in this process


class BriefBusy(RuntimeError):
    pass


def _jsonable(obj):
    return json.loads(json.dumps(obj, default=lambda o: o.isoformat() if hasattr(o, "isoformat") else str(o)))


def save(brief: dict, duration_s: float) -> None:
    w = brief["window"]
    row = {
        "brief_date": date.fromisoformat(brief["date"]),
        "status": brief["status"],
        "complete": brief["complete"],
        "window_start": w["start"],
        "window_end": w["end"],
        "content": _jsonable(brief),
        "generated_at": datetime.now(timezone.utc),
        "duration_s": round(duration_s, 2),
    }
    stmt = insert(briefs).values(**row)
    stmt = stmt.on_conflict_do_update(
        index_elements=[briefs.c.brief_date],
        set_={**{k: stmt.excluded[k] for k in row if k != "brief_date"}, "attempts": briefs.c.attempts + 1},
    )
    with engine.begin() as conn:
        conn.execute(stmt)


def get(day: date) -> dict | None:
    with engine.connect() as conn:
        row = conn.execute(select(briefs).where(briefs.c.brief_date == day)).first()
    return _row(row) if row else None


def latest() -> dict | None:
    with engine.connect() as conn:
        row = conn.execute(select(briefs).order_by(briefs.c.brief_date.desc()).limit(1)).first()
    return _row(row) if row else None


def list_briefs(limit: int = 30) -> list[dict]:
    """Newest first: date, status and headline only (for the archive)."""
    b = briefs.c
    q = (
        select(b.brief_date, b.status, b.complete, b.generated_at,
               b.content["headline"].label("headline"), b.content["stories"].label("stories"))
        .order_by(b.brief_date.desc())
        .limit(limit)
    )  # fmt: skip
    with engine.connect() as conn:
        return [
            {
                "date": r.brief_date,
                "status": r.status,
                "complete": r.complete,
                "generated_at": r.generated_at,
                "headline": r.headline,
                "stories": len(r.stories or []),
            }
            for r in conn.execute(q)
        ]


def _row(row) -> dict:
    return {**row.content, "generated_at": row.generated_at, "attempts": row.attempts, "duration_s": row.duration_s}


def generate(day: date, *, force: bool = True, now: datetime | None = None) -> dict | None:
    """Write (or rewrite) the brief of `day`. Without force, a day that already has a
    complete brief written with AI is left alone and None is returned."""
    from chronodesk_backend.agents.brief import run_brief

    if not force:
        old = get(day)
        if old and old["complete"] and old["status"] != "no_ai":
            log.info("brief %s already complete, skipped (use --force to rewrite)", day)
            return None
    if not _lock.acquire(blocking=False):
        raise BriefBusy("a brief is being written right now")
    try:
        t = time.perf_counter()
        brief = run_brief(day, now)
        duration = time.perf_counter() - t
        save(brief, duration)
        log.info(
            "brief %s: %s, %d stories, %d/%d numbers verified, %d sentences dropped, %.0f s",
            day, brief["status"], len(brief["stories"]), brief["checks"]["numbers_verified"],
            brief["checks"]["numbers_checked"], len(brief["checks"]["dropped"]), duration,
        )  # fmt: skip
        return get(day)
    finally:
        _lock.release()


def needs_run(old: dict | None, ollama_up: bool) -> bool:
    """Should the collector (re)write today's brief? Missing, written before 07:00, or
    written without AI while Ollama is back; at most MAX_ATTEMPTS automatic tries."""
    if old is None:
        return True
    if old.get("attempts", 1) >= MAX_ATTEMPTS:
        return False
    if not old["complete"]:
        return True
    return old["status"] == "no_ai" and ollama_up


def ensure_brief(now: datetime | None = None) -> None:
    """Scheduler job: write today's brief once BRIEF_HOUR_BKK has passed (07:00 Bangkok)."""
    from chronodesk_backend.llm import ollama_available

    now = now or datetime.now(timezone.utc)
    day = brief_day(now)
    if not brief_window(day, now, BRIEF_HOUR_BKK)[2]:
        return  # before 07:00: today's window is not finished yet
    if needs_run(get(day), ollama_available()):
        generate(day, now=now)


def main() -> None:
    import argparse

    from chronodesk_backend.db import init_db

    p = argparse.ArgumentParser(description="Write the ChronoDesk market brief for one day.")
    p.add_argument("--date", type=date.fromisoformat, help="Bangkok day, YYYY-MM-DD (default: today)")
    p.add_argument("--force", action="store_true", help="rewrite even if that day is already complete")
    args = p.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    init_db()
    brief = generate(args.date or brief_day(datetime.now(timezone.utc)), force=args.force)
    if brief:
        print(json.dumps({k: brief[k] for k in ("date", "status", "complete", "headline", "overview", "checks", "timings")},
                         ensure_ascii=False, indent=2, default=str))  # fmt: skip


if __name__ == "__main__":
    main()
