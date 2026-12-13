"""Find the articles that answer a question. Three modes, so they can be compared:

- vanilla: nearest articles by embedding over all time (classic RAG)
- time:    the same, but only articles published inside the question's time window
- graph:   temporal GraphRAG. Inside the window, articles get a bonus for mentioning
           the coins and entities named in the question (rare ones count more), one
           article per story is kept (other publishers become "also on"), and dated
           facts from the knowledge graph are added as a timeline.

Only our own text is returned (title, AI summary, link), never the publisher's.
"""

import math
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from sqlalchemy import select

from chronodesk_backend.agents.timeparse import TimeWindow
from chronodesk_backend.db import articles, engine
from chronodesk_backend.enrich.entities import ENTITY_ALIASES, entity_key
from chronodesk_backend.enrich.tagger import COIN_ALIASES
from chronodesk_backend.graph.store import VECTOR_INDEX, run
from chronodesk_backend.llm import get_embeddings

Mode = Literal["graph", "time", "vanilla"]

# qwen3-embedding works best when the query (not the documents) carries an instruction.
QUERY_INSTRUCTION = "Instruct: Given a question about crypto news, find news articles that answer it\nQuery: "
ENTITY_WEIGHT = 0.03  # bonus per matched coin/entity, times how rare it is in the window
MAX_FACTS = 10
MAX_GAP = 0.15  # graph mode drops articles scoring this much below the best one (off-topic filler)

# Coin names people type, English and Thai -> ticker
COIN_WORDS: dict[str, str] = {
    **{k.lower(): v for k, v in COIN_ALIASES.items()},
    "บิตคอยน์": "BTC", "บิทคอยน์": "BTC", "อีเธอเรียม": "ETH", "อีเธอร์เรียม": "ETH",
    "โซลานา": "SOL", "ริปเปิล": "XRP", "เทเธอร์": "USDT", "ซีแคช": "ZEC",
}  # fmt: skip


@dataclass
class Candidate:
    id: int
    story_id: int
    sim: float  # cosine similarity, 0..1 (Neo4j scales it)
    matched: list[tuple[str, int]] = field(default_factory=list)  # (coin/entity key, articles in window that mention it)
    score: float = 0.0
    also: list[int] = field(default_factory=list)  # other articles of the same story


@dataclass
class Retrieval:
    mode: Mode
    window: TimeWindow
    articles: list[dict]  # rows for the prompt and the citations, best first
    facts: list[dict] = field(default_factory=list)  # {date, text, article_id}
    entities: list[str] = field(default_factory=list)  # coins/entities found in the question
    related: list[dict] = field(default_factory=list)  # {name, count} most mentioned in the results
    window_size: int = 0  # articles inside the window


def question_terms(question: str, entities: list[tuple[str, str]], coins: list[str]) -> tuple[list[str], list[str]]:
    """Coins and graph entities named in the question -> (coin symbols, entity keys).

    `entities` is [(key, name)] from the graph, `coins` the symbols in the graph."""
    q = question.lower()
    found_coins: list[str] = []

    def has(word: str) -> bool:
        if word.isascii():
            return re.search(rf"(?<!\w){re.escape(word)}(?!\w)", q) is not None
        return word in q  # Thai has no spaces between words

    for word, ticker in COIN_WORDS.items():
        if ticker in coins and ticker not in found_coins and has(word):
            found_coins.append(ticker)
    for symbol in coins:
        if symbol not in found_coins and len(symbol) >= 3 and has(symbol.lower()):
            found_coins.append(symbol)

    def short_ok(word: str) -> bool:
        """Words of 3 letters or less must start with a capital: "EU", "Fed", not "us"."""
        if len(word) > 3:
            return True
        return any(m[0][0].isupper() for m in re.finditer(rf"(?<!\w){re.escape(word)}(?!\w)", question, re.I))

    graph_keys = {key for key, _ in entities}
    found_keys: list[str] = []
    for key, _ in entities:
        if key not in found_keys and has(key) and short_ok(key):
            found_keys.append(key)
    # Other spellings the extractor merged: "Fed" -> "federal reserve"
    for alias, name in ENTITY_ALIASES.items():
        key = entity_key(name)
        if key in graph_keys and key not in found_keys and has(alias) and short_ok(alias):
            found_keys.append(key)
    # Drop entities inside longer ones ("sachs" when "goldman sachs" matched).
    found_keys = [k for k in found_keys if not any(k != o and k in o for o in found_keys)]
    return found_coins, found_keys


def rank(
    cands: list[Candidate], window_size: int, k: int, collapse: bool = True, max_gap: float | None = None
) -> list[Candidate]:
    """Score = similarity + ENTITY_WEIGHT × Σ log(1 + N / df) over matched terms.

    df = articles in the window that mention the term, N = articles in the window,
    so a rare name ("Ledger") lifts an article more than a common one ("BTC").
    With collapse, only the best article of each story is kept. With max_gap, stories
    scoring more than max_gap below the best are dropped."""
    for c in cands:
        bonus = sum(math.log(1 + window_size / max(df, 1)) for _, df in c.matched)
        c.score = c.sim + ENTITY_WEIGHT * bonus
    cands = sorted(cands, key=lambda c: (-c.score, c.id))
    if not collapse:
        return cands[:k]
    best: dict[int, Candidate] = {}
    for c in cands:
        if c.story_id in best:
            best[c.story_id].also.append(c.id)
        else:
            best[c.story_id] = c
    out = list(best.values())[:k]
    if max_gap is not None and out:
        out = [c for c in out if c.score >= out[0].score - max_gap]
    return out


def embed_question(question: str) -> list[float]:
    return get_embeddings().embed_query(QUERY_INSTRUCTION + question)


def _window_params(w: TimeWindow) -> dict:
    return {"start": w.start.isoformat() if w.start else None, "end": w.end.isoformat() if w.end else None}


_IN_WINDOW = "($start IS NULL OR a.published_at >= datetime($start)) AND ($end IS NULL OR a.published_at < datetime($end))"


def _vanilla(qvec: list[float], k: int) -> list[Candidate]:
    rows = run(
        f"""CALL db.index.vector.queryNodes('{VECTOR_INDEX}', $k, $q) YIELD node, score
            MATCH (node)-[:PART_OF]->(s:Story)
            RETURN node.id AS id, s.id AS story_id, score""",
        k=k, q=qvec,
    )  # fmt: skip
    return [Candidate(r["id"], r["story_id"], r["score"]) for r in rows]


def _in_window(qvec: list[float], w: TimeWindow, coins: list[str], keys: list[str]) -> list[Candidate]:
    """Every article in the window with its similarity and the question terms it mentions."""
    rows = run(
        f"""
        MATCH (a:Article)-[:PART_OF]->(s:Story) WHERE {_IN_WINDOW}
        OPTIONAL MATCH (a)-[:MENTIONS]->(n)
          WHERE (n:Coin AND n.symbol IN $coins) OR (n:Entity AND n.key IN $keys)
        RETURN a.id AS id, s.id AS story_id, vector.similarity.cosine(a.embedding, $q) AS sim,
               collect(DISTINCT coalesce(n.symbol, n.key)) AS terms
        """,
        q=qvec, coins=coins, keys=keys, **_window_params(w),
    )  # fmt: skip
    df: dict[str, int] = {}
    for r in rows:
        for t in r["terms"]:
            df[t] = df.get(t, 0) + 1
    return [Candidate(r["id"], r["story_id"], r["sim"], [(t, df[t]) for t in r["terms"]]) for r in rows]


def load_articles(ids: list[int]) -> dict[int, dict]:
    a = articles.c
    cols = (a.id, a.url, a.source, a.title, a.title_th, a.summary, a.summary_th, a.coins,
            a.event_type, a.sentiment, a.published_at, a.cluster_id)  # fmt: skip
    with engine.connect() as conn:
        return {r.id: dict(r._mapping) for r in conn.execute(select(*cols).where(a.id.in_(ids)))}


def graph_facts(ids: list[int], keys: list[str], coins: list[str], w: TimeWindow) -> list[dict]:
    """Dated facts from the chosen articles, or about the question's terms inside the window."""
    return run(
        f"""
        MATCH (a:Article)-[:STATES]->(f:Fact)
        WHERE a.id IN $ids OR ({_IN_WINDOW} AND EXISTS {{
            MATCH (f)-[:SUBJECT|OBJECT]->(n) WHERE n.key IN $keys OR n.symbol IN $coins }})
        RETURN a.id AS article_id, f.text AS text, toString(date(f.at)) AS date, a.id IN $ids AS chosen,
               EXISTS {{ MATCH (f)-[:SUBJECT|OBJECT]->(n) WHERE n.key IN $keys OR n.symbol IN $all_coins }} AS touches
        ORDER BY f.at LIMIT 40
        """,
        ids=ids, keys=keys, coins=[c for c in coins if c != "BTC"], all_coins=coins, **_window_params(w),
    )  # fmt: skip


def related_names(ids: list[int]) -> list[dict]:
    """Coins and entities mentioned most in these articles."""
    return run(
        """
        MATCH (a:Article)-[:MENTIONS]->(n) WHERE a.id IN $ids
        RETURN coalesce(n.name, n.symbol) AS name, count(*) AS count ORDER BY count DESC, name LIMIT 8
        """,
        ids=ids,
    )


def retrieve(question: str, window: TimeWindow, mode: Mode = "graph", k: int = 6) -> Retrieval:
    qvec = embed_question(question)
    if mode == "vanilla":
        chosen = _vanilla(qvec, k)
        return Retrieval(mode, window, _rows(chosen), window_size=0)

    coins, keys = [], []
    if mode == "graph":
        names = run("MATCH (e:Entity) RETURN e.key AS key, e.name AS name")
        symbols = [r["s"] for r in run("MATCH (c:Coin) RETURN c.symbol AS s")]
        coins, keys = question_terms(question, [(r["key"], r["name"]) for r in names], symbols)
    cands = _in_window(qvec, window, coins, keys)
    if mode == "time":
        chosen = rank([Candidate(c.id, c.story_id, c.sim) for c in cands], len(cands), k, collapse=False)
        return Retrieval(mode, window, _rows(chosen), window_size=len(cands))

    chosen = rank(cands, len(cands), k, max_gap=MAX_GAP)
    ids = [c.id for c in chosen]
    facts = graph_facts(ids, keys, coins, window) if ids else []
    if keys or coins:  # keep facts about the question's names, plus those of the 2 best articles
        facts = [f for f in facts if f["touches"] or f["article_id"] in ids[:2]]
    # Facts about the question's terms may come from articles not yet chosen: add those
    # articles (a few at most) so every fact can be cited.
    extra = [f["article_id"] for f in facts if not f["chosen"] and f["article_id"] not in ids]
    extra_ids = list(dict.fromkeys(extra))[:3]
    facts = [f for f in facts if f["chosen"] or f["article_id"] in extra_ids][:MAX_FACTS]
    by_id = {c.id: c for c in cands}
    rows = _rows(chosen + [by_id[i] for i in extra_ids if i in by_id])
    return Retrieval(
        mode, window, rows, facts=facts, entities=coins + [_name(keys, k_) for k_ in keys],
        related=related_names([r["id"] for r in rows]), window_size=len(cands),
    )  # fmt: skip


def _name(keys: list[str], key: str) -> str:
    rows = run("MATCH (e:Entity {key: $key}) RETURN e.name AS name", key=key)
    return rows[0]["name"] if rows else key


def _rows(chosen: list[Candidate]) -> list[dict]:
    """Postgres rows for the chosen articles (best first), with score and same-story links."""
    data = load_articles([c.id for c in chosen] + [i for c in chosen for i in c.also])
    shown = {c.id for c in chosen}
    out = []
    for c in chosen:
        if c.id not in data:
            continue
        row = {**data[c.id], "score": round(c.score or c.sim, 4), "matched": [t for t, _ in c.matched]}
        row["also"] = [
            {"source": data[i]["source"], "url": data[i]["url"]}
            for i in c.also
            if i in data and i not in shown and data[i]["source"] != row["source"]
        ]
        out.append(row)
    return out


def published_day(dt: datetime) -> str:
    from chronodesk_backend.agents.timeparse import BKK

    return dt.astimezone(BKK).strftime("%Y-%m-%d")
