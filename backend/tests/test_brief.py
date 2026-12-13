"""Feature 4: the brief's pure parts, and the whole LangGraph flow with fake data
(no Postgres, Ollama or Neo4j needed)."""

from datetime import date, datetime, timedelta, timezone

import pytest

from chronodesk_backend.agents import brief as agent
from chronodesk_backend.brief.numbers import find_numbers, same_numbers, unverified, values_in
from chronodesk_backend.brief.select import brief_day, brief_window, select_top, story_score
from chronodesk_backend.brief.store import MAX_ATTEMPTS, needs_run

UTC = timezone.utc
START = datetime(2026, 12, 12, 0, tzinfo=UTC)  # 07:00 Bangkok
END = datetime(2026, 12, 13, 0, tzinfo=UTC)


def story(id_, *, event="market", sources=1, articles=1, coins=(), sentiment="neutral", hour=12, summary="Something happened."):
    at = START + timedelta(hours=hour)
    return {
        "id": id_, "title": f"Story {id_}", "title_th": f"ข่าว {id_}", "summary": summary, "summary_th": None,
        "url": f"https://example.com/{id_}", "coins": list(coins), "sentiment": sentiment, "event_type": event,
        "published_at": at, "updated_at": at, "sources": [{"source": f"S{i}", "url": "u"} for i in range(sources)],
        "source_count": sources, "article_count": articles, "article_ids": [id_],
    }  # fmt: skip


# --- time window ---------------------------------------------------------------


def test_window_is_the_24_hours_before_7am_bangkok():
    start, end, complete = brief_window(date(2026, 12, 13), datetime(2026, 12, 13, 3, tzinfo=UTC))
    assert (start, end, complete) == (START, END, True)


def test_window_before_7am_stops_now_and_is_not_complete():
    now = datetime(2026, 12, 12, 18, 30, tzinfo=UTC)  # 01:30 Bangkok on Dec 13
    assert brief_day(now) == date(2026, 12, 13)
    start, end, complete = brief_window(date(2026, 12, 13), now)
    assert (start, end, complete) == (START, now, False)


# --- story ranking ----------------------------------------------------------------


def test_more_publishers_and_weightier_events_rank_higher():
    big = story(1, event="hack", sources=3, articles=3)
    small = story(2, event="other")
    assert story_score(big, START, END) > story_score(small, START, END)
    assert [s["id"] for s in select_top([small, big], START, END, 2)] == [1, 2]


def test_select_skips_stories_without_summary_and_caps_each_event_type():
    stories = [story(i, event="hack", sources=2) for i in range(1, 5)] + [story(9, event="etf"), story(10, summary=None)]
    top = select_top(stories, START, END, 5)
    ids = [s["id"] for s in top]
    assert 10 not in ids
    assert sum(1 for s in top if s["event_type"] == "hack") == 2
    assert 9 in ids and all("score" in s for s in top)


def test_btc_and_numbers_add_to_the_score():
    plain = story(1)
    rich = story(2, coins=["BTC"], summary="BTC fell 5% to $46,700.")
    assert story_score(rich, START, END) - story_score(plain, START, END) == pytest.approx(1.5)


# --- numbers ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "values"),
    [
        ("Hacker nets $5.2 million in 12 seconds", [5.2e6, 12]),
        ("$571M weekly inflow, deposits down 92%", [571e6, 92]),
        ("BTC near $46K, 1,034 contracts", [46_000, 1034]),
        ("แฮกเกอร์ขโมย 5.2 ล้านดอลลาร์ ใน 12 วินาที", [5.2e6, 12]),
        ("มูลค่า 1.2 พันล้านดอลลาร์", [1.2e9]),
        ("On Dec 11, 2026 at 07:00 [3], Web3 and L2 (11 ธ.ค. 2569)", []),
        ("$2500 is not a year", [2500]),
    ],
)
def test_find_numbers(text, values):
    assert [n.value for n in find_numbers(text)] == pytest.approx(values)


def test_rounding_is_allowed_but_new_numbers_are_not():
    data = values_in(["Bitcoin dropped nearly 5% to $46,700", "Hacker stole $5.2 million"])
    assert unverified("BTC fell to about $47K [1]", data) == []
    assert unverified("Hackers took $5 million", data) == []
    assert unverified("BTC fell to $50K", data) == ["$50K".lstrip("$")]
    assert unverified("A 24-hour recap", set()) == []  # the window length is always fine


def test_translation_must_keep_numbers():
    assert same_numbers("Hacker stole $5.2 million in 12 seconds", "แฮกเกอร์ขโมย 5.2 ล้านดอลลาร์ใน 12 วินาที")
    assert not same_numbers("ETF inflows of $571 million", "เงินไหลเข้า ETF 57.1 ล้านดอลลาร์")
    assert not same_numbers("BTC fell 5%", "BTC ร่วงลง")  # number lost
    assert not agent.good_thai("Coinbase staking", "Coinbase มีบริการสเตaking")
    assert agent.good_thai("Coinbase staking", "บริการ staking ของ Coinbase")


# --- sentence check ------------------------------------------------------------------


PER_STORY = {1: {46_700.0, 5.0}, 2: {5.2e6}}


def test_sentence_numbers_must_come_from_the_cited_story():
    ok, cited, reason = agent.check_sentence("BTC fell 5% to $46,700 [1].", 2, PER_STORY, set())
    assert ok == "BTC fell 5% to $46,700 [1]." and cited == [1] and reason is None
    bad, _, reason = agent.check_sentence("Hackers stole $46,700 [2].", 2, PER_STORY, set())
    assert bad is None and "46,700" in reason


def test_sentence_without_citation_may_use_any_data_and_bad_marks_are_removed():
    ok, cited, _ = agent.check_sentence("A $5.2 million hack and BTC at $46,700 [7].", 2, PER_STORY, set())
    assert ok == "A $5.2 million hack and BTC at $46,700." and cited == []


def test_advice_is_dropped():
    bad, _, reason = agent.check_sentence("Investors should buy the dip now [1].", 2, PER_STORY, set())
    assert bad is None and reason == "advice"


def test_options_numbers_are_allowed_everywhere():
    opt = options_fixture()
    vals = agent.options_values(opt)
    ok, _, _ = agent.check_sentence("BTC trades near $90K with a put/call ratio of 0.71 [1].", 2, PER_STORY, vals)
    assert ok is not None
    # "$90,100" claims dollar precision, so it must match the data to the dollar
    bad, _, _ = agent.check_sentence("BTC trades at $90,100 [1].", 2, PER_STORY, vals)
    assert bad is None
    assert 1.2 in vals  # "fell 1.2%" for a -1.2 change


def options_fixture():
    at = datetime(2026, 12, 12, 23, tzinfo=UTC)
    return {
        "snapshot_at": at, "baseline_at": at - timedelta(hours=24), "snapshots_in_window": 24,
        "spot": 90_123.4, "baseline_spot": 91_220.0, "spot_change_pct": -1.2, "put_call_ratio": 0.712,
        "baseline_put_call_ratio": 0.69, "volume_put_call_ratio": 0.8, "call_oi": 250_000.0, "put_oi": 178_000.0,
        "call_oi_change": 1500.0, "put_oi_change": -300.0, "oi_usd": 38_000_000_000,
        "nearest": {"expiry": date(2026, 12, 13), "days_to_expiry": 0.33, "max_pain": 91_000.0, "atm_iv": 41.5,
                    "put_call_ratio": 0.9, "oi_usd": 900_000_000, "underlying_price": 90_123.4},
        "biggest": None,
    }  # fmt: skip


def test_options_lines_read_well_and_handle_missing_data():
    lines = agent.options_lines(options_fixture())
    assert lines[0].endswith("BTC price $90,123.")
    assert "Compared with 24 hours earlier: price -1.20%" in lines[1]
    assert any("max pain $91,000" in line for line in lines)
    assert agent.options_lines(None) == ["No options snapshot in this window."]


# --- facts, template, citations ---------------------------------------------------


def test_facts_take_turns_over_stories_and_skip_duplicates():
    top = [story(1), story(2)]
    facts = [{"article_id": 1, "text": f"fact {i}", "date": f"2026-12-1{i}"} for i in range(4)]
    facts += [{"article_id": 2, "text": "FACT 0", "date": "2026-12-15"}, {"article_id": 2, "text": "other", "date": "2026-12-09"},
              {"article_id": 99, "text": "not ours", "date": "2026-12-11"}]  # fmt: skip
    out = agent.pick_facts(facts, top, 3)
    assert [f["text"] for f in out] == ["other", "fact 0", "fact 1"]
    assert [f["n"] for f in out] == [2, 1, 1]


def test_split_cites_keeps_marks_for_after_translation():
    assert agent.split_cites("BTC fell [1][2].") == ("BTC fell.", "[1][2]")


def test_no_ai_check_uses_headlines_in_both_languages():
    top = [story(1), story(2)]
    out = agent.check({"top": top, "draft": None, "facts": [], "options": None, "stats": {}, "timings": {}})
    assert out["status"] == "no_ai"
    assert out["headline"] == {"en": "Story 1", "th": "ข่าว 1"}
    assert out["overview"][1] == {"en": "Story 2 [2].", "th": "ข่าว 2 [2]", "cites": [2]}


def test_check_replaces_a_headline_with_invented_numbers():
    top = [{**story(1), "summary": "BTC fell 5% to $46,700."}]
    state = {"top": top, "facts": [], "options": None, "stats": {"articles": 3, "stories": 1}, "timings": {},
             "draft": {"headline": "BTC crashes 20%", "overview": ["BTC fell 5% [1].", "BTC will hit $100K [1]."]}}  # fmt: skip
    out = agent.check(state)
    assert out["headline"]["en"] == "Story 1" and out["checks"]["headline_replaced"]
    assert [o["en"] for o in out["overview"]] == ["BTC fell 5% [1]."]
    assert out["checks"]["numbers_checked"] == 3 and out["checks"]["numbers_verified"] == 1


# --- scheduler decision ---------------------------------------------------------------


def test_needs_run():
    assert needs_run(None, True)
    assert needs_run({"complete": False, "status": "ok", "attempts": 1}, False)
    assert not needs_run({"complete": True, "status": "ok", "attempts": 1}, True)
    assert needs_run({"complete": True, "status": "no_ai", "attempts": 2}, True)
    assert not needs_run({"complete": True, "status": "no_ai", "attempts": 2}, False)
    assert not needs_run({"complete": False, "status": "ok", "attempts": MAX_ATTEMPTS}, True)


# --- whole workflow with fake data ------------------------------------------------------


@pytest.fixture
def fake_data(monkeypatch):
    def use(stories, options=None):
        stats = {"articles": len(stories), "stories": len(stories)}
        monkeypatch.setattr(agent.data, "news_in_window", lambda s, e: (stories, stats))
        monkeypatch.setattr(agent.data, "options_at", lambda s, e: options)
        monkeypatch.setattr(agent.data, "graph_facts", lambda ids, limit: [])
        monkeypatch.setattr("chronodesk_backend.llm.ollama_available", lambda: False)
        agent._graph = None

    return use


def test_workflow_without_news_says_so(fake_data):
    fake_data([], options_fixture())
    b = agent.run_brief(date(2026, 12, 13), now=datetime(2026, 12, 13, 3, tzinfo=UTC))
    assert b["status"] == "no_news" and b["complete"]
    assert b["stories"] == [] and b["options"]["spot"] == 90_123.4
    assert b["headline"]["th"]


def test_workflow_without_ollama_uses_the_template(fake_data):
    fake_data([story(1, event="hack", sources=2), story(2)])
    b = agent.run_brief(date(2026, 12, 13), now=datetime(2026, 12, 12, 18, tzinfo=UTC))
    assert b["status"] == "no_ai" and not b["complete"]
    assert [s["n"] for s in b["stories"]] == [1, 2]
    assert b["options"] is None and b["models"] is None
    assert b["disclaimer"]["en"].startswith("Information only")
