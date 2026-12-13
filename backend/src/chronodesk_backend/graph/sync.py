"""Step 5: copy enriched articles from Postgres into the Neo4j knowledge graph.

Idempotent: an article is MERGEd and its old edges and facts are replaced, so a
re-sync never duplicates anything. Only our own text goes in (title, AI summary,
link), never the publisher's description.

    uv run chronodesk-graph            # sync what is new
    uv run chronodesk-graph --rebuild  # wipe the graph and rebuild it from Postgres
"""

import argparse
import logging
from datetime import datetime, timezone

from sqlalchemy import or_, select, update

from chronodesk_backend.db import articles, engine
from chronodesk_backend.enrich.entities import MAX_ATTEMPTS as ENTITY_MAX_ATTEMPTS
from chronodesk_backend.enrich.entities import entity_key
from chronodesk_backend.graph.store import ensure_schema, graph_stats, neo4j_available, run

log = logging.getLogger(__name__)

BATCH = 50

UPSERT = """
UNWIND $rows AS r
MERGE (a:Article {id: r.id})
SET a.url = r.url, a.source = r.source, a.title = r.title, a.summary = r.summary,
    a.sentiment = r.sentiment, a.event_type = r.event_type,
    a.published_at = datetime(r.published_at), a.embedding = r.embedding
WITH a, r
CALL (a) {
  OPTIONAL MATCH (a)-[:STATES]->(f:Fact) DETACH DELETE f
}
CALL (a) {
  OPTIONAL MATCH (a)-[old:MENTIONS|PART_OF]->() DELETE old
}
MERGE (s:Story {id: r.story_id})
MERGE (a)-[:PART_OF]->(s)
FOREACH (c IN r.coins |
  MERGE (k:Coin {symbol: c})
  MERGE (a)-[:MENTIONS {at: a.published_at}]->(k))
FOREACH (e IN r.entities |
  MERGE (n:Entity {key: e.key}) ON CREATE SET n.name = e.name, n.type = e.type
  MERGE (a)-[:MENTIONS {at: a.published_at}]->(n))
WITH a, r
UNWIND r.facts AS f
CREATE (a)-[:STATES]->(x:Fact {relation: f.relation, object: f.object, at: a.published_at,
                               article_id: a.id, text: f.text})
WITH x, f
CALL (x, f) {
  OPTIONAL MATCH (s) WHERE (s:Coin AND s.symbol = f.subject_key) OR (s:Entity AND s.key = f.subject_key)
  FOREACH (_ IN CASE WHEN s IS NULL THEN [] ELSE [1] END | MERGE (x)-[:SUBJECT]->(s))
}
CALL (x, f) {
  OPTIONAL MATCH (o) WHERE f.object_key IS NOT NULL
    AND ((o:Coin AND o.symbol = f.object_key) OR (o:Entity AND o.key = f.object_key))
  FOREACH (_ IN CASE WHEN o IS NULL THEN [] ELSE [1] END | MERGE (x)-[:OBJECT]->(o))
}
RETURN count(*) AS facts
"""


def graph_row(r) -> dict:
    """One Postgres article -> parameters for UPSERT."""
    coins = list(r.coins or [])
    entities = [{"key": entity_key(e["name"]), "name": e["name"], "type": e["type"]} for e in (r.entities or [])]
    entity_keys = {e["key"] for e in entities}

    def key_of(name: str) -> str | None:
        if name in coins:
            return name
        return entity_key(name) if entity_key(name) in entity_keys else None

    facts = []
    for f in r.facts or []:
        subject_key = key_of(f["subject"])
        if subject_key is None:
            continue
        facts.append(
            {
                "subject_key": subject_key,
                "object_key": key_of(f["object"]),
                "relation": f["relation"],
                "object": f["object"],
                "text": f"{f['subject']} {f['relation']} {f['object']}",
            }
        )
    return {
        "id": r.id,
        "url": r.url,
        "source": r.source,
        "title": r.title,
        "summary": r.summary,
        "sentiment": r.sentiment,
        "event_type": r.event_type,
        "published_at": r.published_at.isoformat(),
        "embedding": [float(x) for x in r.embedding],
        "story_id": r.cluster_id or r.id,
        "coins": coins,
        "entities": entities,
        "facts": facts,
    }


def sync_pending(limit: int = 500, everything: bool = False) -> dict[str, int]:
    """Copy articles that are embedded and have their entities (or gave up on them)."""
    if not neo4j_available():
        log.info("graph: Neo4j is not reachable, will try again next run")
        return {"synced": 0}
    ensure_schema()
    a = articles.c
    q = (
        select(a.id, a.url, a.source, a.title, a.summary, a.sentiment, a.event_type, a.published_at,
               a.embedding, a.cluster_id, a.coins, a.entities, a.facts)
        .where(a.embedding.is_not(None),
               or_(a.entities_at.is_not(None), a.entity_attempts >= ENTITY_MAX_ATTEMPTS))
        .order_by(a.published_at.asc())
        .limit(limit)
    )  # fmt: skip
    if not everything:
        q = q.where(a.graph_synced_at.is_(None))
    with engine.connect() as conn:
        rows = conn.execute(q).all()

    for i in range(0, len(rows), BATCH):
        chunk = rows[i : i + BATCH]
        run(UPSERT, rows=[graph_row(r) for r in chunk])
        with engine.begin() as conn:
            conn.execute(
                update(articles)
                .where(a.id.in_([r.id for r in chunk]))
                .values(graph_synced_at=datetime.now(timezone.utc))
            )
    return {"synced": len(rows)}


def rebuild() -> dict:
    """Delete everything in Neo4j and copy all articles again."""
    run("MATCH (n) DETACH DELETE n")  # a few thousand nodes: one transaction is fine
    with engine.begin() as conn:
        conn.execute(update(articles).values(graph_synced_at=None))
    total = 0
    while (n := sync_pending()["synced"]) > 0:
        total += n
    return {"synced": total, **graph_stats()}


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Copy enriched articles into the Neo4j graph")
    parser.add_argument("--rebuild", action="store_true", help="wipe the graph and rebuild it")
    args = parser.parse_args()
    from chronodesk_backend.db import init_db

    init_db()
    if args.rebuild:
        print(rebuild())
    else:
        print(sync_pending(), graph_stats())


if __name__ == "__main__":
    main()
