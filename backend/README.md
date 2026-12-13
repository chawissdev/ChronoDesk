# ChronoDesk backend

FastAPI + LangChain + LangGraph. Python 3.13, managed with [uv](https://docs.astral.sh/uv/).

```bash
uv sync                    # install dependencies
uv run chronodesk-backend  # API on http://127.0.0.1:8000 (docs at /docs)
```

| Package | Purpose |
|---|---|
| `collectors/` | RSS news and hourly Deribit options snapshots |
| `enrich/` | LangChain summary, tags, sentiment, duplicate clustering |
| `graph/` | Temporal knowledge graph in Neo4j |
| `agents/` | LangGraph agents for Ask and Daily Brief |
| `api/` | Endpoints for the Next.js frontend |
