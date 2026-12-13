from datetime import date, datetime, timedelta, timezone

import pytest

from chronodesk_backend.agents.timeparse import BKK, parse_rules, resolve_window

# Monday 14 Dec 2026, 09:00 in Bangkok
NOW = datetime(2026, 12, 14, 9, tzinfo=BKK).astimezone(timezone.utc)


def bkk_days(first: date, last: date) -> tuple[datetime, datetime]:
    start = datetime(first.year, first.month, first.day, tzinfo=BKK).astimezone(timezone.utc)
    end = datetime(last.year, last.month, last.day, tzinfo=BKK) + timedelta(days=1)
    return start, end.astimezone(timezone.utc)


@pytest.mark.parametrize(
    "question, first, last",
    [
        ("What happened on December 10?", date(2026, 12, 10), date(2026, 12, 10)),
        ("Why did BTC fall on Dec 11, 2026?", date(2026, 12, 11), date(2026, 12, 11)),
        ("ETF flows between Dec 9 and Dec 12", date(2026, 12, 9), date(2026, 12, 12)),
        ("Ledger news Dec 9-11", date(2026, 12, 9), date(2026, 12, 11)),
        ("news on 2026-12-12", date(2026, 12, 12), date(2026, 12, 12)),
        ("เกิดอะไรขึ้นกับ BTC วันที่ 10 ธ.ค.", date(2026, 12, 10), date(2026, 12, 10)),
        ("ข่าวแฮ็กช่วง 9-11 ธันวาคม 2569", date(2026, 12, 9), date(2026, 12, 11)),
        ("ข่าว 9 ธ.ค. ถึง 12 ธ.ค.", date(2026, 12, 9), date(2026, 12, 12)),
        ("What happened yesterday?", date(2026, 12, 13), date(2026, 12, 13)),
        ("ข่าวเมื่อวานมีอะไรบ้าง", date(2026, 12, 13), date(2026, 12, 13)),
        ("What was the news 3 days ago?", date(2026, 12, 11), date(2026, 12, 11)),
        ("Why did BTC drop last week?", date(2026, 12, 7), date(2026, 12, 13)),
        ("สัปดาห์ที่แล้ว ETH เป็นอย่างไร", date(2026, 12, 7), date(2026, 12, 13)),
        ("What happened on Friday?", date(2026, 12, 11), date(2026, 12, 11)),
        ("Last month in crypto", date(2026, 11, 1), date(2026, 11, 30)),
    ],
)
def test_calendar_windows(question, first, last):
    w = parse_rules(question, NOW)
    assert w is not None and w.source == "question"
    start, end = bkk_days(first, last)
    assert (w.start, w.end) == (start, min(end, NOW))


def test_date_without_year_is_never_in_the_future():
    w = parse_rules("What happened on Dec 20?", NOW)
    assert w.start == bkk_days(date(2025, 12, 20), date(2025, 12, 20))[0]


@pytest.mark.parametrize(
    "question, hours",
    [("BTC in the last 3 days", 72), ("past 48 hours", 48), ("7 วันที่ผ่านมา", 168), ("ย้อนหลัง 2 วัน", 48)],
)
def test_rolling_windows(question, hours):
    w = parse_rules(question, NOW)
    assert (w.start, w.end) == (NOW - timedelta(hours=hours), NOW)


def test_this_week_is_never_just_a_few_hours():
    assert parse_rules("What happened this week?", NOW).start == NOW - timedelta(days=7)  # Monday
    thursday = NOW + timedelta(days=3)
    assert parse_rules("ข่าวสัปดาห์นี้", thursday).start == bkk_days(date(2026, 12, 14), date(2026, 12, 14))[0]


def test_today_and_since():
    assert parse_rules("Any hacks today?", NOW).start == bkk_days(date(2026, 12, 14), date(2026, 12, 14))[0]
    w = parse_rules("What changed since Dec 11?", NOW)
    assert (w.start, w.end) == (bkk_days(date(2026, 12, 11), date(2026, 12, 11))[0], NOW)


@pytest.mark.parametrize("question", ["What is the latest on Ethereum?", "Will the market crash", "May I ask about BTC"])
def test_no_time_in_question(question):
    assert parse_rules(question, NOW) is None


def test_default_and_explicit_windows():
    w = resolve_window("What is new with Solana?", NOW, default_days=7, use_llm=False)
    assert (w.source, w.start, w.end) == ("default", NOW - timedelta(days=7), NOW)
    w = resolve_window("Dec 10 news", NOW, explicit=(date(2026, 12, 9), date(2026, 12, 9)))
    assert w.source == "explicit"
    assert (w.start, w.end) == bkk_days(date(2026, 12, 9), date(2026, 12, 9))
