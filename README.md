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

Deribit's free API only gives the current state, so these hourly snapshots are the history.
All times are stored in UTC. Logs: `docker compose logs -f collector`.
To run it outside Docker: `cd backend && uv run chronodesk-collect`.

### API

| Endpoint | Returns |
|---|---|
| `GET /api/stats` | article count per source, snapshot count and range |
| `GET /api/news?limit=50&source=Decrypt` | latest articles |
| `GET /api/options/expiries` | call/put open interest and put/call ratio per expiry (latest snapshot) |
| `GET /api/options/strikes?expiry=YYYY-MM-DD` | open interest and volume per strike |

## Status

- [x] Week 1: collectors for news and options snapshots
- [ ] Feature 1 · News
- [ ] Feature 2 · Options
- [ ] Feature 3 · Ask
- [ ] Feature 4 · Brief
- [ ] Evaluation: vanilla RAG vs. RAG + time filter vs. temporal GraphRAG (RAGAS)

> Research tool, not investment advice.
