"""Runs the enrichment steps in order: tag -> entities -> translate -> cluster -> graph.

Each step works through the whole batch before the next starts, so Ollama swaps
models on the GPU once per step instead of once per article (8 GB VRAM cannot
hold the chat and translation models together). Tag and entities both use
LLM_MODEL, so they run back to back. The last step copies new articles into
Neo4j (Feature 3) and is skipped while Neo4j is down.

Back-fill everything now:  uv run chronodesk-enrich
"""

import logging

from chronodesk_backend.enrich.dedupe import cluster_pending
from chronodesk_backend.enrich.entities import extract_pending
from chronodesk_backend.enrich.tagger import tag_pending
from chronodesk_backend.enrich.translate import translate_pending
from chronodesk_backend.graph.sync import sync_pending
from chronodesk_backend.llm import ollama_available

log = logging.getLogger("chronodesk.enrich")


def run_enrichment() -> dict | None:
    """One batch of each step. Returns counts, or None if Ollama is not running."""
    if not ollama_available():
        log.info("enrich: Ollama is not reachable, will try again next run")
        return None
    result = {
        "tag": tag_pending(),
        "entities": extract_pending(),
        "translate": translate_pending(),
        "cluster": cluster_pending(),
    }
    try:
        result["graph"] = sync_pending()
    except Exception:  # the graph is a copy; never let it block enrichment
        log.exception("graph sync failed")
    if any(sum(v.values()) for v in result.values()):
        log.info("enrich: %s", result)
    return result


def main() -> None:
    """Repeat batches until nothing is left (used for the first back-fill)."""
    import time

    from chronodesk_backend.db import init_db

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    init_db()
    start = time.perf_counter()
    while True:
        result = run_enrichment()
        if result is None or not any(sum(v.values()) for v in result.values()):
            break
    log.info("enrich: back-fill done in %.0f s", time.perf_counter() - start)


if __name__ == "__main__":
    main()
