"""Step 3: group articles about the same story (from different sources) into one cluster.

Each article gets an embedding of "title. summary". A new article joins the
cluster of the most similar earlier article if the cosine similarity is at
least DEDUPE_THRESHOLD and both were published within DEDUPE_WINDOW_HOURS.
Otherwise it starts its own cluster (cluster_id = its own id).

A few hundred articles fall in a 48 h window, so plain Python is fast enough.
Vector search at scale moves to Neo4j in Feature 3.
"""

import logging
import math
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import bindparam, select, update

from chronodesk_backend.config import DEDUPE_THRESHOLD, DEDUPE_WINDOW_HOURS, ENRICH_BATCH
from chronodesk_backend.db import articles, engine
from chronodesk_backend.llm import get_embeddings

log = logging.getLogger(__name__)


@dataclass
class Candidate:
    id: int
    cluster_id: int
    published_at: datetime
    vec: list[float]


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


def best_match(
    vec: list[float],
    published_at: datetime,
    candidates: list[Candidate],
    window: timedelta = timedelta(hours=DEDUPE_WINDOW_HOURS),
) -> tuple[Candidate | None, float]:
    """Most similar candidate inside the time window, with its score."""
    best, best_score = None, -1.0
    for c in candidates:
        if abs(c.published_at - published_at) > window:
            continue
        score = cosine(vec, c.vec)
        if score > best_score:
            best, best_score = c, score
    return best, best_score


def assign_cluster(
    article_id: int,
    vec: list[float],
    published_at: datetime,
    candidates: list[Candidate],
    threshold: float = DEDUPE_THRESHOLD,
) -> int:
    """cluster_id for a new article: an existing cluster, or its own id."""
    match, score = best_match(vec, published_at, candidates)
    if match is not None and score >= threshold:
        return match.cluster_id
    return article_id


def embed_text(title: str, summary: str | None) -> str:
    return f"{title}. {summary}" if summary else title


def cluster_pending(limit: int = ENRICH_BATCH * 2) -> dict[str, int]:
    """Embed and cluster tagged articles that have no embedding yet, oldest first."""
    a = articles.c
    with engine.connect() as conn:
        rows = conn.execute(
            select(a.id, a.title, a.summary, a.published_at)
            .where(a.enriched_at.is_not(None), a.embedding.is_(None))
            .order_by(a.published_at.asc())
            .limit(limit)
        ).all()
        if not rows:
            return {"clustered": 0, "joined": 0}
        window = timedelta(hours=DEDUPE_WINDOW_HOURS)
        known = conn.execute(
            select(a.id, a.cluster_id, a.published_at, a.embedding).where(
                a.embedding.is_not(None),
                a.published_at >= rows[0].published_at - window,
                a.published_at <= rows[-1].published_at + window,
            )
        ).all()

    candidates = [Candidate(k.id, k.cluster_id or k.id, k.published_at, k.embedding) for k in known]
    vectors = get_embeddings().embed_documents([embed_text(r.title, r.summary) for r in rows])

    joined = 0
    for r, vec in zip(rows, vectors):
        cluster_id = assign_cluster(r.id, vec, r.published_at, candidates)
        joined += cluster_id != r.id
        with engine.begin() as conn:
            conn.execute(
                update(articles).where(a.id == r.id).values(embedding=vec, cluster_id=cluster_id)
            )
        candidates.append(Candidate(r.id, cluster_id, r.published_at, vec))
    return {"clustered": len(rows), "joined": joined}


def recluster_all(threshold: float = DEDUPE_THRESHOLD) -> dict[str, int]:
    """Redo every cluster from the stored embeddings, oldest first (no new embedding calls).

    Run after changing DEDUPE_THRESHOLD:
        uv run python -m chronodesk_backend.enrich.dedupe
    """
    a = articles.c
    with engine.connect() as conn:
        rows = conn.execute(
            select(a.id, a.published_at, a.embedding)
            .where(a.embedding.is_not(None))
            .order_by(a.published_at.asc(), a.id.asc())
        ).all()

    candidates: list[Candidate] = []
    changes: list[dict] = []
    for r in rows:
        cluster_id = assign_cluster(r.id, r.embedding, r.published_at, candidates, threshold)
        candidates.append(Candidate(r.id, cluster_id, r.published_at, r.embedding))
        changes.append({"row_id": r.id, "cid": cluster_id})

    if changes:
        with engine.begin() as conn:
            conn.execute(
                update(articles)
                .where(a.id == bindparam("row_id"))
                .values(cluster_id=bindparam("cid")),
                changes,
            )
    joined = sum(c["cid"] != c["row_id"] for c in changes)
    return {"articles": len(changes), "joined": joined, "stories": len(changes) - joined}


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    print(recluster_all())
