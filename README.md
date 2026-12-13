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
├─ docker-compose.yml # Postgres + Neo4j
└─ .env.example       # copy to .env (never commit .env)
```

## Run locally

```bash
cp .env.example .env          # then set passwords
docker compose up -d          # Postgres :5432, Neo4j :7474 / :7687

cd backend && uv sync && uv run chronodesk-backend   # http://127.0.0.1:8000
cd frontend && npm install && npm run dev            # http://localhost:3000
```

## Status

- [ ] Week 1: collectors for news and options snapshots
- [ ] Feature 1 · News
- [ ] Feature 2 · Options
- [ ] Feature 3 · Ask
- [ ] Feature 4 · Brief
- [ ] Evaluation: vanilla RAG vs. RAG + time filter vs. temporal GraphRAG (RAGAS)

> Research tool, not investment advice.
