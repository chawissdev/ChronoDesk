import os
from datetime import date, datetime, timedelta, timezone

import pytest

from chronodesk_backend.options.retention import hourly_cutoff, pick_keepers

UTC = timezone.utc
NOW = datetime(2026, 12, 14, 3, 30, tzinfo=UTC)


def hourly(day: date, hours=range(24)) -> list[datetime]:
    return [datetime(day.year, day.month, day.day, h, tzinfo=UTC) for h in hours]


def test_cutoff_is_start_of_day():
    assert hourly_cutoff(NOW, 30) == datetime(2026, 11, 14, tzinfo=UTC)


def test_recent_days_keep_every_hour():
    cutoff = hourly_cutoff(NOW, 30)
    times = hourly(date(2026, 11, 14)) + hourly(date(2026, 12, 13))
    assert pick_keepers(times, cutoff) == set(times)


def test_old_day_keeps_only_0800():
    cutoff = hourly_cutoff(NOW, 30)
    times = hourly(date(2026, 11, 13)) + hourly(date(2026, 11, 1))
    assert pick_keepers(times, cutoff) == {
        datetime(2026, 11, 13, 8, tzinfo=UTC),
        datetime(2026, 11, 1, 8, tzinfo=UTC),
    }


def test_missing_0800_keeps_nearest_and_earlier_on_tie():
    cutoff = hourly_cutoff(NOW, 30)
    day = date(2026, 11, 10)
    # 07:00 and 09:00 are both one hour away: keep the earlier one.
    assert pick_keepers(hourly(day, [3, 7, 9, 20]), cutoff) == {datetime(2026, 11, 10, 7, tzinfo=UTC)}
    # Off-the-hour start-up snapshot that is closer than any hourly one wins.
    odd = datetime(2026, 11, 10, 8, 14, tzinfo=UTC)
    assert pick_keepers([*hourly(day, [6, 10]), odd], cutoff) == {odd}


def test_already_thinned_days_stay_the_same():
    cutoff = hourly_cutoff(NOW, 30)
    daily = [datetime(2026, 10, d, 8, tzinfo=UTC) for d in range(1, 31)]
    assert pick_keepers(daily, cutoff) == set(daily)


def test_day_is_counted_in_utc_not_bangkok_time():
    cutoff = hourly_cutoff(NOW, 30)
    bkk = timezone(timedelta(hours=7))
    # 14:00 Bangkok = 07:00 UTC on 5 Nov; 16:00 Bangkok = 09:00 UTC.
    times = [datetime(2026, 11, 5, 14, tzinfo=bkk), datetime(2026, 11, 5, 16, 30, tzinfo=bkk)]
    assert pick_keepers(times, cutoff) == {times[0]}


# --- Optional: against a real, throw-away Postgres database -------------------
# TEST_DATABASE_URL=postgresql+psycopg://user:pass@localhost:5432/chronodesk_test uv run pytest
TEST_DB = os.environ.get("TEST_DATABASE_URL")


@pytest.mark.skipif(not TEST_DB, reason="set TEST_DATABASE_URL to a throw-away database")
def test_prune_and_history_on_real_database(monkeypatch):
    from sqlalchemy import create_engine, func, insert, select

    from chronodesk_backend.api import routes
    from chronodesk_backend.db import metadata, options_snapshots
    from chronodesk_backend.options.retention import prune_options

    assert "test" in TEST_DB, "refusing to run on a database without 'test' in its name"
    eng = create_engine(TEST_DB)
    metadata.drop_all(eng, tables=[options_snapshots])
    metadata.create_all(eng, tables=[options_snapshots])

    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    times = [now - timedelta(hours=h) for h in range(0, 24 * 40, 1)]  # 40 days, hourly
    rows = [
        {
            "snapshot_at": t,
            "instrument_name": f"BTC-X-{k}-{c}",
            "currency": "BTC",
            "expiry": (now + timedelta(days=7)).date(),
            "strike": k,
            "option_type": c,
            "open_interest": 10.0 if c == "C" else 5.0,
            "volume": 1.0,
            "mark_iv": 50.0,
            "underlying_price": 100.0,
        }
        for t in times
        for k in (90.0, 100.0, 110.0)
        for c in ("C", "P")
    ]
    with eng.begin() as conn:
        conn.execute(insert(options_snapshots), rows)

    result = prune_options(now=now, hourly_days=30, engine=eng)
    cutoff = hourly_cutoff(now, 30)
    with eng.connect() as conn:
        left = list(conn.scalars(select(func.distinct(options_snapshots.c.snapshot_at))))
    old = sorted(t for t in left if t < cutoff)
    # The first synthetic day starts mid-day, so it keeps its nearest snapshot instead.
    assert all(t.astimezone(UTC).hour == 8 for t in old[1:])
    assert len(old) == len({t.date() for t in old}) == result["snapshots_kept_daily"]
    assert len([t for t in left if t >= cutoff]) == len([t for t in times if t >= cutoff])
    assert result["rows_deleted"] == result["snapshots_deleted"] * 6

    # The history endpoints still work over mixed hourly + daily data.
    monkeypatch.setattr(routes, "engine", eng)
    all_points = routes.option_history(expiry=None, days=40)
    one_expiry = routes.option_history(expiry=(now + timedelta(days=7)).date(), days=40)
    assert len(all_points) == len(one_expiry) == len([t for t in left if t >= now - timedelta(days=40)])
    assert all_points[0]["put_call_ratio"] == 0.5
    assert one_expiry[0]["max_pain"] is not None and one_expiry[-1]["atm_iv"] == 50
    metadata.drop_all(eng, tables=[options_snapshots])
