"""Runs the collectors on a timer. Start with: uv run chronodesk-collect

- News: every NEWS_INTERVAL_MINUTES (default 20)
- Enrichment (tag, translate, cluster): every ENRICH_INTERVAL_MINUTES (default 5);
  skipped quietly while Ollama is not running
- BTC options: every hour at minute 0 (UTC)
- Retention: daily at 03:30 UTC, options older than OPTIONS_HOURLY_DAYS are
  thinned to one snapshot a day (news is kept forever)
- Brief: every hour at minute 2 (and at start-up) it checks today's brief. The
  first run after 07:00 Bangkok (00:02 UTC, after the 07:00 options snapshot) writes
  it; later runs only rewrite it if it was written early or while Ollama was off.
News and enrichment also run at start-up; options too, unless the last
snapshot is under 55 minutes old.
"""

import logging
from datetime import datetime, timezone

from apscheduler.schedulers.blocking import BlockingScheduler

from chronodesk_backend.brief.store import ensure_brief
from chronodesk_backend.collectors.deribit import collect_options, minutes_since_last_snapshot
from chronodesk_backend.collectors.news import collect_news
from chronodesk_backend.config import ENRICH_INTERVAL_MINUTES, NEWS_INTERVAL_MINUTES
from chronodesk_backend.db import init_db
from chronodesk_backend.enrich.pipeline import run_enrichment
from chronodesk_backend.options.retention import prune_options

log = logging.getLogger("chronodesk.scheduler")


def _safe(job):
    def run():
        try:
            job()
        except Exception:
            log.exception("job %s failed", job.__name__)

    run.__name__ = job.__name__
    return run


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    for noisy in ("httpx", "apscheduler"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    init_db()

    news, options, enrich = _safe(collect_news), _safe(collect_options), _safe(run_enrichment)
    news()
    # Skip the start-up snapshot if a recent one exists, so restarts
    # do not add extra snapshots between the hourly ones.
    age = minutes_since_last_snapshot()
    if age is None or age >= 55:
        options()
    else:
        log.info("options: last snapshot %.0f min ago, waiting for the hourly run", age)

    sched = BlockingScheduler(timezone="UTC")
    sched.add_job(news, "interval", minutes=NEWS_INTERVAL_MINUTES, id="news", name="news", coalesce=True)
    sched.add_job(
        options, "cron", minute=0, id="options", name="options", coalesce=True, misfire_grace_time=600
    )
    # After the 03:00 UTC backup (backup service in docker-compose.yml).
    sched.add_job(
        _safe(prune_options), "cron", hour=3, minute=30, id="retention", name="retention",
        coalesce=True, misfire_grace_time=3600,
    )
    # Enrichment can take minutes, so it runs inside the scheduler (its own thread,
    # never two at once) instead of blocking start-up.
    sched.add_job(
        enrich,
        "interval",
        minutes=ENRICH_INTERVAL_MINUTES,
        id="enrich",
        name="enrich",
        coalesce=True,
        max_instances=1,
        next_run_time=datetime.now(timezone.utc),
    )
    # Feature 4: daily brief. Hourly check, cheap unless a brief is due; max_instances=1
    # so a slow brief is never started twice.
    sched.add_job(
        _safe(ensure_brief), "cron", minute=2, id="brief", name="brief", coalesce=True,
        max_instances=1, misfire_grace_time=1800, next_run_time=datetime.now(timezone.utc),
    )
    log.info(
        "collectors running: news every %d min, enrich every %d min, options hourly, retention 03:30 UTC, "
        "brief after 07:00 Bangkok",
        NEWS_INTERVAL_MINUTES,
        ENRICH_INTERVAL_MINUTES,
    )
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        pass


if __name__ == "__main__":
    main()
