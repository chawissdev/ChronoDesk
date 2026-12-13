# ChronoDesk

**Crypto research platform with temporal GraphRAG.**

Trading research is scattered across many sites. ChronoDesk puts it in one place:

| Feature | What it does | AI |
|---|---|---|
| **News** | Crypto news from many sources, summarized, tagged and de-duplicated | LangChain |
| **Options** | BTC open interest and volume by strike, put/call ratio, max pain (Deribit) | — |
| **Ask** | Chat about the news in any time window, with citations | Temporal GraphRAG + LangGraph |
| **Brief** | Automatic market brief every morning at 07:00 (Asia/Bangkok) | LangGraph |

## Architecture

```mermaid
flowchart TD
  RSS[RSS news] --> C[Collectors]
  D[Deribit API] --> C
  B[Binance via ccxt] --> C
  C --> PG[(Postgres)]
  C --> N4J[(Neo4j graph + vectors)]
  PG --> API[FastAPI + LangGraph agents]
  N4J --> API
  API --> FE[Next.js frontend]
```

## Project layout

```
ChronoDesk/
├─ frontend/          # Next.js (App Router, Tailwind)
├─ backend/           # FastAPI, collectors, LangChain, LangGraph
├─ eval/questions.csv # time-scoped test questions for RAGAS
├─ docker-compose.yml # Postgres + Neo4j + collector
└─ .env.example       # copy to .env (never commit .env)
```

## Run locally

```bash
cp .env.example .env          # then set passwords
docker compose up -d --build  # Postgres :5432, Neo4j :7474 / :7687, collector (24/7)

cd backend && uv sync && uv run chronodesk-backend   # http://127.0.0.1:8000/docs
cd frontend && npm install && npm run dev            # http://localhost:3000
```

### Collector

The `collector` service runs all the time while Docker is up:

| Job | Source | Schedule |
|---|---|---|
| News | RSS: CoinDesk, Cointelegraph, The Block, Decrypt | every 20 min (`NEWS_INTERVAL_MINUTES`) |
| Options | Deribit `get_book_summary_by_currency` (all BTC options) | every hour at :00 UTC |
| Enrich | local LLM via Ollama: tag, translate, group duplicates | every 5 min (`ENRICH_INTERVAL_MINUTES`) |

Deribit's free API only gives the current state, so these hourly snapshots are the history.
All times are stored in UTC. Logs: `docker compose logs -f collector`.
To run it outside Docker: `cd backend && uv run chronodesk-collect`.

### Local AI (Ollama)

All AI runs on your own machine through [Ollama](https://ollama.com) and LangChain, so it costs nothing per call.
Ollama runs on the host (not in Docker) to use the GPU; the collector reaches it at `host.docker.internal:11434`.

```bash
ollama pull qwen3.5:9b                      # tagging and summaries (English)
ollama pull qwen3-embedding:0.6b            # embeddings, Thai and English
ollama pull scb10x/typhoon-translate1.5-4b  # English -> Thai translation
cd backend && uv run python -m chronodesk_backend.llm   # quick check
```

If Ollama is off, the enrich job just waits; news and options collection keep running.

### Feature 1 · News pipeline

```mermaid
flowchart LR
  RSS[RSS articles] --> T[Tag<br/>qwen3.5:9b]
  T --> TR[Translate to Thai<br/>Typhoon Translate]
  TR --> E[Embed<br/>qwen3-embedding]
  E --> D[Group same story<br/>cosine ≥ DEDUPE_THRESHOLD, ±48 h]
  D --> API["/api/news"] --> UI["/news page (EN / TH)"]
```

- **Tag**: one structured LangChain call per article (`with_structured_output` + Pydantic) gives a two-sentence English summary in our own words, coin tickers, sentiment and event type. Names like "Bitcoin" are normalised to `BTC`.
- **Translate**: title and summary are translated separately, then checked (Thai script share, length, no stray Cyrillic or CJK). A failed check retries, then falls back to `qwen3.5:9b`; if all fail the site shows English.
- **Group**: articles about the same event from different sites share a `cluster_id`, so the page shows one card with "Also on …".
- **Copyright**: the site shows only the headline, our own AI summary and links to the publishers, never the publisher's text.
- Back-fill everything now instead of waiting for the job: `cd backend && uv run chronodesk-enrich`.
- Tests: `cd backend && uv run pytest`.

### API

| Endpoint | Returns |
|---|---|
| `GET /api/stats` | article count per source, tagged and translated counts, snapshot count and range |
| `GET /api/news?hours=24&coin=BTC&sentiment=bullish&event_type=etf&source=Decrypt&limit=50` | stories (duplicates grouped), newest first, with Thai fields |
| `GET /api/news/coins?hours=24` | most mentioned coins in the time range |
| `GET /api/options/expiries` | call/put open interest and put/call ratio per expiry (latest snapshot) |
| `GET /api/options/strikes?expiry=YYYY-MM-DD` | open interest and volume per strike |

## Status

- [x] Week 1: collectors for news and options snapshots
- [x] Feature 1 · News: tagging, Thai translation, duplicate grouping, `/news` page with filters and EN/TH switch
- [ ] Feature 2 · Options
- [ ] Feature 3 · Ask
- [ ] Feature 4 · Brief
- [ ] Evaluation: vanilla RAG vs. RAG + time filter vs. temporal GraphRAG (RAGAS)

> Research tool, not investment advice.
