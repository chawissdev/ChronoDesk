"""Runs the collectors on a timer. Start with: uv run chronodesk-collect

- News: every NEWS_INTERVAL_MINUTES (default 20)
- BTC options: every hour at minute 0 (UTC)
News also runs once at start-up; options too, unless the last snapshot
is under 55 minutes old.
"""

import logging

from apscheduler.schedulers.blocking import BlockingScheduler

from chronodesk_backend.collectors.deribit import collect_options, minutes_since_last_snapshot
from chronodesk_backend.collectors.news import collect_news
from chronodesk_backend.config import NEWS_INTERVAL_MINUTES
from chronodesk_backend.db import init_db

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

    news, options = _safe(collect_news), _safe(collect_options)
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
    log.info("collectors running: news every %d min, options hourly", NEWS_INTERVAL_MINUTES)
    try:
        sched.start()
    except (KeyboardInterrupt, SystemExit):
        pass


if __name__ == "__main__":
    main()
