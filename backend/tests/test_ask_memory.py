"""Feature 3: short chat memory (condense step + window carry-over) and the API shape.
No Ollama, Postgres or Neo4j needed: the model is a fake."""

from datetime import datetime, timezone

from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from chronodesk_backend.agents import ask as ask_mod
from chronodesk_backend.agents.ask import clean_standalone, condense, format_history, pick_window, turn_window
from chronodesk_backend.api.routes import AskRequest

NOW = datetime(2026, 12, 14, 3, 0, tzinfo=timezone.utc)  # 10:00 in Bangkok
# Dec 11 in Bangkok = 2026-12-10T17:00Z .. 2026-12-11T17:00Z
DEC11 = {"start": "2026-12-10T17:00:00+00:00", "end": "2026-12-11T17:00:00+00:00"}
TURN = {"question": "ทำไม BTC ร่วงวันที่ 11 ธ.ค.?", "answer": "BTC ร่วงเพราะ ETF outflow [1]", "window": DEC11}


def fake_model(reply: str, seen: list):
    def run(prompt):
        seen.append(prompt.to_string())
        return AIMessage(content=reply)

    return lambda **_: RunnableLambda(run)


def test_history_lists_the_previous_window_and_its_neighbours():
    text = format_history([TURN])
    assert "Q1: ทำไม BTC ร่วงวันที่ 11 ธ.ค.?" in text
    assert "covered 2026-12-11" in text
    assert "the day before is 2026-12-10, the day after is 2026-12-12" in text


def test_turn_window_ignores_missing_or_broken_windows():
    assert turn_window({"question": "x"}) is None
    assert turn_window({"question": "x", "window": {"start": "nope", "end": None}}) is None
    w = turn_window(TURN)
    assert w is not None and w.source == "history"


def test_condense_rewrites_follow_up(monkeypatch):
    seen: list = []
    monkeypatch.setattr(ask_mod, "get_chat_model", fake_model("ทำไม BTC ร่วงวันที่ 2026-12-12?", seen))
    out = condense({"question": "แล้ววันถัดมาล่ะ?", "lang": "th", "now": NOW, "history": [TURN]})
    assert out["standalone"] == "ทำไม BTC ร่วงวันที่ 2026-12-12?"
    assert "the day after is 2026-12-12" in seen[0]


def test_condense_without_history_does_not_call_the_model(monkeypatch):
    def boom(**_):
        raise AssertionError("model called")

    monkeypatch.setattr(ask_mod, "get_chat_model", boom)
    assert condense({"question": "BTC news?", "lang": "en"})["standalone"] == "BTC news?"


def test_condense_falls_back_when_the_model_fails(monkeypatch):
    def down(**_):
        raise ConnectionError("ollama down")

    monkeypatch.setattr(ask_mod, "get_chat_model", down)
    assert condense({"question": "and then?", "lang": "en", "now": NOW, "history": [TURN]})["standalone"] == "and then?"


def test_clean_standalone():
    assert clean_standalone('<think>x</think>"Standalone question: Why did ETH fall?"', "q?") == "Why did ETH fall?"
    assert clean_standalone("", "q?") == "q?"
    assert clean_standalone("x" * 600, "q?") == "q?"
    assert clean_standalone("ทำไม BTC ร่วงวันที่ 10-12-2026?", "q?") == "ทำไม BTC ร่วงวันที่ 2026-12-10?"


def test_follow_up_without_time_words_keeps_the_previous_window():
    state = {"standalone": "What did Ledger say about it?", "now": NOW, "history": [TURN]}
    w = pick_window(state)
    assert w.source == "history"
    assert w.start.isoformat() == DEC11["start"]


def test_follow_up_with_its_own_date_uses_that_date():
    state = {"standalone": "Why did BTC fall on 2026-12-12?", "now": NOW, "history": [TURN]}
    w = pick_window(state)
    assert w.source == "question"
    assert w.start.isoformat() == "2026-12-11T17:00:00+00:00"


def test_time_words_typed_in_the_follow_up_win_over_the_rewrite():
    # the model turned "this week" into a wrong date; the typed words decide the window
    state = {"question": "ETH news this week?", "standalone": "ETH news on 2026-12-20?", "now": NOW, "history": [TURN]}
    w = pick_window(state)
    assert w.source == "question" and w.phrase and "week" in w.phrase


def test_api_request_without_history_still_works():
    req = AskRequest(question="Why did BTC fall?")
    assert req.history == []
    req = AskRequest.model_validate({"question": "แล้ววันถัดมาล่ะ?", "lang": "th", "history": [TURN]})
    assert req.history[0].window is not None and req.history[0].window.start is not None
