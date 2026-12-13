"""Feature 3: pure parts of the Ask pipeline (no Ollama, Postgres or Neo4j needed)."""

from datetime import datetime, timezone
from types import SimpleNamespace

from chronodesk_backend.agents.ask import clean_citations, format_facts, format_window
from chronodesk_backend.agents.retrieve import Candidate, question_terms, rank
from chronodesk_backend.agents.timeparse import TimeWindow
from chronodesk_backend.enrich.entities import Entity, Extraction, Fact, clean_extraction, entity_key
from chronodesk_backend.graph.sync import graph_row

ENTITIES = [("ledger", "Ledger"), ("goldman sachs", "Goldman Sachs"), ("sachs", "Sachs"),
            ("european union", "European Union"), ("federal reserve", "Federal Reserve")]  # fmt: skip
COINS = ["BTC", "ETH", "SOL", "ZEC"]


# --- citations ---------------------------------------------------------------


def test_citations_keep_valid_numbers_in_order_of_use():
    text, cited = clean_citations("BTC fell [2]. The Fed hiked [1, 2]. Ledger [9].", 3)
    assert text == "BTC fell [2]. The Fed hiked [1][2]. Ledger."
    assert cited == [2, 1]


def test_citations_strip_think_block_and_handle_no_citations():
    text, cited = clean_citations("<think>hmm [1]</think>Nothing in the sources.", 2)
    assert text == "Nothing in the sources."
    assert cited == []


def test_facts_cite_their_source_number():
    rows = [{"id": 10}, {"id": 20}]
    facts = [{"date": "2026-12-11", "text": "Ledger fixed flaw", "article_id": 20},
             {"date": "2026-12-12", "text": "orphan fact", "article_id": 99}]  # fmt: skip
    out = format_facts(facts, rows)
    assert "- 2026-12-11: Ledger fixed flaw [2]" in out
    assert "orphan" not in out
    assert format_facts([], rows) == ""


def test_window_is_shown_in_bangkok_time():
    w = TimeWindow(datetime(2026, 12, 10, 17, tzinfo=timezone.utc), datetime(2026, 12, 11, 17, tzinfo=timezone.utc), "question")
    assert format_window(w) == "2026-12-11 00:00 to 2026-12-12 00:00"


# --- question terms ----------------------------------------------------------


def test_question_terms_find_coins_and_entities():
    coins, keys = question_terms("Why did Bitcoin and $ETH drop after the Ledger news?", ENTITIES, COINS)
    assert coins == ["BTC", "ETH"]
    assert keys == ["ledger"]


def test_question_terms_thai_coin_names_and_nested_entities():
    coins, keys = question_terms("บิตคอยน์ กับ Goldman Sachs เมื่อวาน", ENTITIES, COINS)
    assert coins == ["BTC"]
    assert keys == ["goldman sachs"]  # "sachs" is inside it and dropped


def test_question_terms_short_keys_need_exact_case():
    assert question_terms("What did the EU decide?", ENTITIES, COINS)[1] == ["european union"]
    assert question_terms("Did the Fed hike?", ENTITIES, COINS)[1] == ["federal reserve"]
    assert question_terms("tell us if prices got fed up", ENTITIES, COINS)[1] == []
    assert question_terms("Is Solana up?", ENTITIES, COINS)[0] == ["SOL"]
    assert question_terms("Is the solution near?", ENTITIES, COINS)[0] == []


# --- ranking -------------------------------------------------------------------


def test_rare_entity_lifts_an_article_above_a_slightly_closer_one():
    cands = [Candidate(1, 1, 0.80), Candidate(2, 2, 0.78, [("ledger", 3)]), Candidate(3, 3, 0.70)]
    assert [c.id for c in rank(cands, window_size=100, k=3)] == [2, 1, 3]


def test_common_terms_add_less_than_rare_ones():
    a = rank([Candidate(1, 1, 0.5, [("BTC", 90)])], 100, 1)[0].score
    b = rank([Candidate(2, 2, 0.5, [("ledger", 2)])], 100, 1)[0].score
    assert 0.5 < a < b


def test_rank_collapses_stories_and_keeps_k():
    cands = [Candidate(1, 7, 0.9), Candidate(2, 7, 0.85), Candidate(3, 8, 0.8), Candidate(4, 9, 0.7)]
    out = rank(cands, 10, k=2)
    assert [c.id for c in out] == [1, 3]
    assert out[0].also == [2]
    assert [c.id for c in rank([Candidate(c.id, c.story_id, c.sim) for c in cands], 10, k=2, collapse=False)] == [1, 2]


# --- entity extraction -> graph --------------------------------------------------


def test_clean_extraction_normalises_and_drops_coins():
    ex = Extraction(
        entities=[Entity(name="the Fed", type="org"), Entity(name="Bitcoin", type="product"),
                  Entity(name="Federal Reserve", type="org"), Entity(name="Jerome  Powell", type="person")],
        facts=[Fact(subject="Fed", relation="Raised rates by", object="25 bps"),
               Fact(subject="Bitcoin", relation="fell below", object="$48K"),
               Fact(subject="Someone", relation="said", object="hi")],
    )  # fmt: skip
    entities, facts = clean_extraction(ex, coins=[])
    assert entities == [{"name": "Federal Reserve", "type": "org"}, {"name": "Jerome Powell", "type": "person"}]
    assert facts == [
        {"subject": "Federal Reserve", "relation": "raised rates by", "object": "25 bps"},
        {"subject": "BTC", "relation": "fell below", "object": "$48K"},
    ]


def test_graph_row_links_facts_to_nodes_and_keeps_only_our_text():
    r = SimpleNamespace(
        id=5, url="https://x/a", source="CoinDesk", title="Fed hikes", summary="Our summary.",
        sentiment="bearish", event_type="macro", published_at=datetime(2026, 12, 9, tzinfo=timezone.utc),
        embedding=[0.1] * 4, cluster_id=None, coins=["BTC"],
        entities=[{"name": "Federal Reserve", "type": "org"}],
        facts=[{"subject": "Federal Reserve", "relation": "raised rates by", "object": "25 bps"},
               {"subject": "BTC", "relation": "fell after", "object": "Federal Reserve"},
               {"subject": "Nobody", "relation": "x", "object": "y"}],
    )  # fmt: skip
    p = graph_row(r)
    assert p["story_id"] == 5 and p["entities"][0]["key"] == entity_key("Federal Reserve")
    assert [(f["subject_key"], f["object_key"]) for f in p["facts"]] == [
        ("federal reserve", None), ("BTC", "federal reserve")]  # fmt: skip
    assert "rss_summary" not in p and p["summary"] == "Our summary."


# --- eval scoring ----------------------------------------------------------------


def test_story_scores():
    from chronodesk_backend.agents.evaluate import story_scores

    assert story_scores([5, 5, 7, 9], {7, 9, 11}, k=6) == {"hit1": 0.0, "recall3": 1 / 3, "recall": 2 / 3, "mrr": 1 / 3}
    assert story_scores([3, 2], {3}, k=6) == {"hit1": 1.0, "recall3": 1.0, "recall": 1.0, "mrr": 1.0}


def test_window_matches_gold_days():
    from datetime import date

    from chronodesk_backend.agents.evaluate import EVAL_NOW, window_matches
    from chronodesk_backend.agents.timeparse import resolve_window

    assert window_matches(resolve_window("BTC on Dec 11?", EVAL_NOW, use_llm=False), date(2026, 12, 11), date(2026, 12, 11))
    assert window_matches(resolve_window("ETF news yesterday", EVAL_NOW, use_llm=False), date(2026, 12, 13), date(2026, 12, 13))
    assert not window_matches(resolve_window("BTC on Dec 11?", EVAL_NOW, use_llm=False), date(2026, 12, 12), date(2026, 12, 12))


def test_rank_max_gap_drops_off_topic_filler():
    cands = [Candidate(1, 1, 0.90), Candidate(2, 2, 0.80), Candidate(3, 3, 0.70)]
    assert [c.id for c in rank(cands, 10, k=6, max_gap=0.15)] == [1, 2]
    assert len(rank(cands, 10, k=6)) == 3
