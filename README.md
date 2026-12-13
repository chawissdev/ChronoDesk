# ChronoDesk

**Crypto research platform with temporal GraphRAG.**

Trading research is scattered across many sites. ChronoDesk puts it in one place:

| Feature | What it does | AI |
|---|---|---|
| **News** | Crypto news from many sources, summarized, tagged and de-duplicated | LangChain |
| **Options** | BTC open interest by strike, put/call ratio, max pain, IV smile and term structure (Deribit) | — |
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
├─ docker-compose.yml # Postgres + Neo4j + collector + backup
├─ ops/backup.sh      # daily pg_dump, newest 7 kept in ./backups/
└─ .env.example       # copy to .env (never commit .env)
```

## Run locally

```bash
cp .env.example .env          # then set passwords
docker compose up -d --build  # Postgres :5432, Neo4j :7474 / :7687, collector (24/7), daily backup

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
| Retention | thin old options snapshots (see below) | daily 03:30 UTC |

Deribit's free API only gives the current state, so these hourly snapshots are the history.
All times are stored in UTC. Logs: `docker compose logs -f collector`.
To run it outside Docker: `cd backend && uv run chronodesk-collect`.

### Data retention and backups

| Data | Kept | Why |
|---|---|---|
| News articles | forever | raw material for the time-aware knowledge graph |
| Options snapshots, last 30 days | every hourly snapshot | detail for the charts |
| Options snapshots, older | one per day: the one nearest 08:00 UTC (Deribit settlement) | ~1,000 rows per snapshot would grow ~3 GB a year; daily rows keep expired contracts, e.g. to compare max pain with the settlement price later |

- The 30 days are `OPTIONS_HOURLY_DAYS` in `.env`. Logic and tests: `backend/src/chronodesk_backend/options/retention.py`, `backend/tests/test_retention.py`. Run it by hand: `cd backend && uv run python -m chronodesk_backend.options.retention`.
- **Backups**: the `backup` service (`ops/backup.sh`) writes `pg_dump` files (custom format) to `./backups/` at start-up and every day at 03:00 UTC, and keeps the newest 7 (`BACKUP_KEEP`). The folder is git-ignored. Logs: `docker compose logs backup`.
- **Restore** a backup (replaces the current tables):

  ```bash
  docker compose stop collector
  docker exec -i chronodesk-postgres-1 sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < backups/chronodesk-YYYYMMDD-HHMM.dump
  docker compose start collector
  ```

- Neo4j is not backed up: the graph is built from Postgres and can be rebuilt at any time.
- Optional database test (uses a throw-away database whose name contains `test`):
  `TEST_DATABASE_URL=postgresql+psycopg://USER:PASS@localhost:5432/chronodesk_test uv run pytest`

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

### Feature 2 · BTC options desk

```mermaid
flowchart LR
  D[Deribit<br/>hourly snapshot] --> PG[(options_snapshots)]
  PG --> A[analytics.py<br/>max pain · P/C · IV smile · ATM IV · ΔOI]
  A --> API["/api/options/*"] --> UI["/options page<br/>SVG charts, EN / TH"]
```

- **Open interest by strike**: calls above the line, puts below, with lines for the price and max pain. "Near price" shows ±30% of the price, stretched to include max pain.
- **Max pain**: the settlement price at which option buyers are paid the least: for each strike price P, sum `call OI × max(P − K, 0) + put OI × max(K − P, 0)` over all strikes K and take the lowest. Cross-checked against a separate SQL calculation.
- **Put/call ratio**: put OI ÷ call OI, for the whole market and per expiry, plus a 24h-volume version.
- **IV smile and term structure**: mark IV per strike (out-of-the-money side), and IV at the current price per expiry (straight-line interpolation between the two nearest strikes).
- **OI change**: compared with the newest snapshot at least 24 hours old (or the oldest one while history is shorter).
- All maths is plain functions in `backend/src/chronodesk_backend/options/analytics.py` with unit tests; the charts are server-rendered SVG, so the page ships no chart library.
- Max pain and put/call ratio describe positioning. They are not trading signals.

### API

| Endpoint | Returns |
|---|---|
| `GET /api/stats` | article count per source, tagged and translated counts, snapshot count and range |
| `GET /api/news?hours=24&coin=BTC&sentiment=bullish&event_type=etf&source=Decrypt&limit=50` | stories (duplicates grouped), newest first, with Thai fields |
| `GET /api/news/coins?hours=24` | most mentioned coins in the time range |
| `GET /api/options/summary` | whole market, latest snapshot: price, OI (BTC and USD), put/call ratios, OI change vs ~24 h ago |
| `GET /api/options/expiries` | per expiry: days left, OI, put/call ratio, max pain, ATM IV |
| `GET /api/options/strikes?expiry=YYYY-MM-DD` | one expiry: OI, volume, IV, OI change and buyer payout per strike, plus max pain |
| `GET /api/options/history?expiry=YYYY-MM-DD&days=7` | one point per snapshot: price, OI, put/call ratio (with an expiry: also max pain and ATM IV) |

## Status

- [x] Week 1: collectors for news and options snapshots
- [x] Feature 1 · News: tagging, Thai translation, duplicate grouping, `/news` page with filters and EN/TH switch
- [x] Feature 2 · Options: max pain, put/call ratio, IV smile and term structure, OI change, `/options` page with charts (EN/TH switch now in the top bar on every page)
- [x] Data retention: hourly options for 30 days then one per day, news kept forever, daily `pg_dump` backups (newest 7)
- [ ] Feature 3 · Ask
- [ ] Feature 4 · Brief
- [ ] Evaluation: vanilla RAG vs. RAG + time filter vs. temporal GraphRAG (RAGAS)

> Research tool, not investment advice.
