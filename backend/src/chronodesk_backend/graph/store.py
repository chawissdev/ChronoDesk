"""Neo4j connection and schema for the temporal knowledge graph.

    (:Article {id, title, summary, source, url, published_at, embedding})
        -[:MENTIONS {at}]->  (:Coin {symbol}) | (:Entity {key, name, type})
        -[:PART_OF]->        (:Story {id})          same event, several publishers
        -[:STATES]->         (:Fact {relation, object, at})
                                -[:SUBJECT]-> (:Coin | :Entity)
                                -[:OBJECT]->  (:Coin | :Entity)   only if the object is one

Time lives on the edges and facts (`at` = when the article was published), so every
question can be limited to a time window. Postgres stays the source of truth.
"""

from functools import lru_cache

from neo4j import Driver, GraphDatabase
from neo4j.exceptions import Neo4jError, ServiceUnavailable

from chronodesk_backend.config import NEO4J_PASSWORD, NEO4J_URI, NEO4J_USER

EMBED_DIM = 1024  # qwen3-embedding:0.6b
VECTOR_INDEX = "article_embedding"

SCHEMA = [
    "CREATE CONSTRAINT article_id IF NOT EXISTS FOR (a:Article) REQUIRE a.id IS UNIQUE",
    "CREATE CONSTRAINT coin_symbol IF NOT EXISTS FOR (c:Coin) REQUIRE c.symbol IS UNIQUE",
    "CREATE CONSTRAINT entity_key IF NOT EXISTS FOR (e:Entity) REQUIRE e.key IS UNIQUE",
    "CREATE CONSTRAINT story_id IF NOT EXISTS FOR (s:Story) REQUIRE s.id IS UNIQUE",
    "CREATE INDEX article_published IF NOT EXISTS FOR (a:Article) ON (a.published_at)",
    "CREATE INDEX fact_at IF NOT EXISTS FOR (f:Fact) ON (f.at)",
    f"""CREATE VECTOR INDEX {VECTOR_INDEX} IF NOT EXISTS FOR (a:Article) ON (a.embedding)
        OPTIONS {{indexConfig: {{`vector.dimensions`: {EMBED_DIM}, `vector.similarity_function`: 'cosine'}}}}""",
]


@lru_cache
def get_driver() -> Driver:
    return GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASSWORD), notifications_min_severity="WARNING")


def neo4j_available() -> bool:
    """True if Neo4j answers. Lets jobs skip quietly when it is off."""
    try:
        get_driver().verify_connectivity()
        return True
    except (ServiceUnavailable, Neo4jError, OSError, ValueError):
        return False


def ensure_schema() -> None:
    with get_driver().session() as s:
        for stmt in SCHEMA:
            s.run(stmt)


def run(query: str, **params) -> list[dict]:
    """Run one read or write query and return the rows as dicts."""
    records, _, _ = get_driver().execute_query(query, params)
    return [r.data() for r in records]


def graph_stats() -> dict:
    row = run(
        """
        CALL () { MATCH (a:Article) RETURN count(a) AS articles, min(a.published_at) AS first,
                  max(a.published_at) AS last }
        CALL () { MATCH (e:Entity) RETURN count(e) AS entities }
        CALL () { MATCH (c:Coin) RETURN count(c) AS coins }
        CALL () { MATCH (s:Story) RETURN count(s) AS stories }
        CALL () { MATCH (f:Fact) RETURN count(f) AS facts }
        CALL () { MATCH ()-[m:MENTIONS]->() RETURN count(m) AS mentions }
        RETURN articles, entities, coins, stories, facts, mentions,
               toString(first) AS first, toString(last) AS last
        """
    )[0]
    return row
