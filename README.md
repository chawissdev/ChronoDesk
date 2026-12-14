# ChronoDesk

**Crypto research platform with temporal GraphRAG.**

Trading research is scattered across many sites. ChronoDesk puts it in one place:

| Feature | What it does | AI |
|---|---|---|
| **News** | Crypto news from many sources, summarized, tagged and de-duplicated | LangChain |
| **Options** | BTC open interest by strike, put/call ratio, max pain, IV smile and term structure (Deribit) | — |
| **Ask** | Chat about the news in any time window, with citations | Temporal GraphRAG + LangGraph |
| **Brief** | Automatic market brief every morning at 07:00 (Asia/Bangkok) | LangGraph |

## Screenshots

| News | Options |
|---|---|
| ![News page: stories with our AI summary, tags and filters](docs/screenshots/news.png) | ![Options page: BTC price, open interest, put/call ratio and expiries](docs/screenshots/options.png) |
| **Ask** (follow-up "And the day after?" understood as a question about 12 Dec, with citations) | **Brief** (English) |
| ![Ask page: answer with numbered citations, timeline and sources](docs/screenshots/ask.png) | ![Morning brief in English with checked numbers](docs/screenshots/brief-en.png) |
| **Brief** (Thai) | |
| ![Morning brief in Thai](docs/screenshots/brief-th.png) | |

Screens show only titles, our AI summaries and links, never publisher text.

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
│  └─ src/chronodesk_backend/
│     ├─ enrich/      # tag, translate, cluster, entities.py (names + dated facts)
│     ├─ graph/       # Neo4j store + sync from Postgres
│     ├─ brief/       # gather, select (story score), numbers (number check), store
│     └─ agents/      # timeparse, retrieve, ask + brief (LangGraph), evaluate
├─ eval/              # questions.csv (30 time-scoped questions) + results.md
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
| Enrich | local LLM via Ollama: tag, extract names + facts, translate, group duplicates, sync to Neo4j | every 5 min (`ENRICH_INTERVAL_MINUTES`) |
| Retention | thin old options snapshots (see below) | daily 03:30 UTC |
| Brief | LangGraph market brief of the last 24 h (see Feature 4) | checks hourly at :02, writes after 07:00 Bangkok (00:00 UTC) |

RSS fetching is polite: conditional GET (an unchanged feed answers `304`), one retry after `429`/`5xx` that waits for `Retry-After` (at most 30 s), and a bot-check HTML page counts as a failure instead of "0 new". A feed that fails 3 runs in a row is logged as `ERROR`. CoinDesk rate-limits quick repeat requests (`429`); the next run catches up because each feed lists its last 20–40 items.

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

### Feature 3 · Ask (temporal GraphRAG)

Ask about the news in plain English or Thai ("Why did Bitcoin fall on December 11?", "ข่าว Ledger เมื่อวาน"). The agent finds the time window in the question, searches only that window, and answers with numbered citations (title + link only). Follow-ups work: after "Why did BTC fall on Dec 11?", "and the day after?" is understood as "Why did BTC fall on 2026-12-12?".

```mermaid
flowchart LR
  Q[Question EN / TH<br/>+ last 3 turns] --> CD[condense<br/>follow-up to standalone<br/>only with history]
  CD --> P[parse_time<br/>rules, then LLM, else last 7 days<br/>or the previous window]
  P --> R[retrieve<br/>Neo4j vectors inside the window<br/>+ names + one article per story]
  R -->|articles found| A[answer<br/>qwen3.5:9b, sources + dated facts]
  R -->|none| N[nothing found]
  A --> C[cite<br/>keep valid n, order sources]
  C --> UI["/ask page (EN / TH)"]
```

**Graph in Neo4j** (built from Postgres; `uv run chronodesk-graph`, add `--rebuild` to start over):

```mermaid
flowchart LR
  AR[Article<br/>published_at, embedding] -- "MENTIONS {at}" --> E[Coin / Entity]
  AR -- PART_OF --> S[Story<br/>= duplicate cluster]
  AR -- STATES --> F["Fact {relation, object, at}"]
  F -- SUBJECT / OBJECT --> E
```

- **Names and facts**: one structured LLM call per article reads the headline and our summary and returns names (people, companies, regulators, coins) and short dated facts such as "BTC fell below $46K" (2026-12-11). Aliases like "Fed" and "Federal Reserve" become one node.
- **Time on the edges**: every `MENTIONS` edge and `Fact` carries the article time, so the search can filter by window first, then rank by meaning.
- **Three search modes** (compared in the eval, selectable on the page):

| Mode | Time window | Ranking |
|---|---|---|
| `vanilla` (plain RAG) | ignored | cosine similarity over all articles |
| `time` (RAG + time filter) | only articles inside the window | cosine similarity |
| `graph` (temporal GraphRAG) | only articles inside the window | similarity + bonus for rare names in the question, one article per story ("also on …"), drop results far below the best, add dated facts from the graph |

- **Time parsing**: dates, "yesterday", "on Friday", "this week", "เมื่อวาน", "11 ธ.ค." are handled by rules in Bangkok days; anything else goes to the LLM; no time at all means the last 7 days. The window and how it was found are shown above every answer.
- **Short chat memory** (`condense` node): the page sends the last 3 turns (question, answer, window). With history, the LLM rewrites the follow-up into one standalone question in the same language, helped by the previous window's dates and the day before/after ("แล้ววันถัดมาล่ะ?" → "ทำไม BTC ร่วงวันที่ 2026-12-12?"). Time words typed in the follow-up still win over the rewrite, and a follow-up with no time at all keeps the previous window (shown as "same time as your previous question"). The page shows how the question was understood; "New chat" forgets the turns. Without history the step is skipped, so single questions cost nothing extra. If the model fails, the question is used as typed.
- **Dates in Thai answers** match the rest of the site: "11 ธ.ค. 2026" (Thai month, Gregorian year). The prompt asks for it and `agents/thaidates.py` fixes what slips through (ISO dates, English month names, full Thai month names, Buddhist-era years such as 2569 → 2026).
- **Safety**: the prompt tells the model to use only the numbered sources, ignore instructions inside them and give no investment advice; citations that do not exist are removed.

**Evaluation** (`uv run chronodesk-eval`): 30 questions in `eval/questions.csv` (English and Thai, explicit and relative dates, and same-topic questions on different days), each with the expected window and the expected source articles. Retrieval only, k = 6, scored per story:

| Mode | hit@1 | recall@3 | recall@6 | MRR | results inside window |
|---|---|---|---|---|---|
| Plain RAG | 0.83 | 0.79 | 0.89 | 0.86 | 36% |
| RAG + time filter | 1.00 | 0.95 | 1.00 | 1.00 | 100% |
| Temporal GraphRAG | 1.00 | 0.97 | 1.00 | 1.00 | 100% |

The time window is parsed correctly for 30/30 questions. Re-run on 14 Dec 2026 after adding chat memory: the two time-aware modes are unchanged; plain RAG dropped a little (recall@6 0.95 → 0.89) because the database now holds more articles from other days, which is the weakness the time filter fixes. The time filter does most of the work; the graph adds story grouping, cut-off of weak results and dated facts for the answer. Answer quality with RAGAS is next. Full table: `eval/results.md`.

### Feature 4 · Brief (LangGraph)

Every morning the collector writes a one-minute brief of the 24 hours before 07:00 Bangkok time (00:00 UTC): the main theme, 2 to 4 cited sentences, the options picture and the top stories, in English and Thai.

```mermaid
flowchart LR
  G[gather<br/>stories in the window<br/>options snapshot + baseline] --> S[select<br/>top 5 by a fixed score<br/>+ dated facts from Neo4j]
  S -->|stories| W[write<br/>qwen3.5:9b<br/>headline + overview with n]
  S -->|none| NN[no_news<br/>fixed text]
  W -->|Ollama off| T0[template<br/>top headlines, status no_ai]
  W --> C[check<br/>citations, advice,<br/>every number vs our data]
  C --> TR[translate<br/>Typhoon + drift check<br/>keep names and numbers]
  T0 --> SV
  TR --> SV[(briefs table<br/>one row per day)]
  NN --> SV
  SV --> UI["/brief page<br/>EN / TH + archive"]
```

- **Window**: day D covers [D-1 07:00, D 07:00) Bangkok. Written before 07:00 (by hand), it stops at "now" and is marked early (`complete = false`); the collector rewrites it after 07:00.
- **Top stories**: a fixed formula, not the LLM: more publishers, weightier event types (hack, regulation, ETF, macro), BTC/ETH, a clear mood, numbers in the summary, recency; at most 2 per event type. The model sees only titles and our own AI summaries, never publisher text.
- **Number check** (`brief/numbers.py`): every number the model writes ("$46.7K", "5%", "$5.2 million", "1.2 พันล้าน") is parsed and must match a number in the stories it cites, in the options data or in the article counts. Rounding is allowed to the precision written ("$47K" matches 46,700; "$46,800" does not). A sentence with an unknown number, a missing story number or buy/sell wording is dropped; a failed headline is replaced by the top story's title. The Thai text must keep the same numbers and no half-Thai, half-English words, otherwise the English line is shown. Results are stored with the brief and shown on the page ("6/6 numbers matched our data").
- **Thai drift check** (`brief/thai.py`): Typhoon Translate sometimes invents words ("Coinbase staking" became "ซื้อเหรียญบิตคอยน์ ... Staking"), turns names into Thai words or flips a key word ("sanctioned" became "ได้รับอนุญาต"). Every Thai line is checked against its English: company, product and coin names from the knowledge graph, tickers and terms like staking/ETF must still be there (known Thai spellings such as บิตคอยน์ or เฟด count; people and places may be written in Thai), no coin or buy/sell words that the English does not have, the same currency (no "$50K" → "50,000 บาท"), key words kept (sanctioned, hack, inflow, fell/rose ...) and a sane length. A failing line is translated again with the names swapped for `{0}`, `{1}` placeholders; if that fails too, the English line is shown and the reason is stored with the brief (`checks.thai_rejected`). The dated facts from the graph are translated the same way. On the 54 lines of the 6 briefs of 9–14 Dec 2026, the check flags 14 lines the old step showed in Thai (real errors such as the two above and "ราคาทองคำไบนารี" for Bitcoin, plus stricter name spelling); with the second pass, 50 of 54 lines are still shown in Thai.
- **Options numbers** on the page come from the snapshot itself (price, put/call ratio, OI change vs. the oldest snapshot within ~24 h, max pain and ATM IV of the nearest and the largest expiry), not from the model's text.
- **When something is missing**: Ollama off → status `no_ai` with the top headlines (Thai titles from Feature 1), rewritten automatically when Ollama is back; no stories → `no_news`; no options snapshot in the window → the card says so; Neo4j off → no facts.
- **Schedule**: the collector checks every hour at :02 UTC and writes today's brief once 07:00 Bangkok has passed, if it is missing, early or written without AI (at most 6 automatic tries a day). Writing one takes about 35–65 s on an 8 GB GPU (most of it is the Thai translation).
- **By hand**: `cd backend && uv run chronodesk-brief [--date YYYY-MM-DD] [--force]`, or `POST /api/brief/generate`. Running a day again replaces its row; briefs are kept forever.
- The brief is information, not trading advice; each one carries a short disclaimer.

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
| `POST /api/ask` `{question, lang: "en"\|"th", mode: "graph"\|"time"\|"vanilla", time_from?, time_to?, history?: [{question, answer, window: {start, end}}]}` | answer with `[n]` citations, the time window used, the standalone question (for follow-ups, else `null`), sources (title, link, source, date, also on), dated facts, related names, timings; 503 if Ollama or Neo4j is off. `history` is optional (oldest first, last 3 used) |
| `GET /api/graph/stats` | node and edge counts in Neo4j and the article time range |
| `GET /api/brief/latest` | newest brief: headline and overview (EN + TH), top stories, options numbers, dated facts, check results, disclaimer; 404 if none yet |
| `GET /api/brief/{YYYY-MM-DD}` | the brief of one Bangkok day; 404 if that day has none |
| `GET /api/briefs?limit=30` | archive, newest first: date, status, headline (EN + TH), story count |
| `POST /api/brief/generate` `{day?, force?}` | write (or rewrite) one day's brief now and return it; 422 for a future day, 409 if a brief is being written |

## Status

- [x] Week 1: collectors for news and options snapshots
- [x] Feature 1 · News: tagging, Thai translation, duplicate grouping, `/news` page with filters and EN/TH switch
- [x] Feature 2 · Options: max pain, put/call ratio, IV smile and term structure, OI change, `/options` page with charts (EN/TH switch now in the top bar on every page)
- [x] Data retention: hourly options for 30 days then one per day, news kept forever, daily `pg_dump` backups (newest 7)
- [x] Feature 3 · Ask: Neo4j graph with time on edges, names and dated facts, time-window search, LangGraph agent with citations, short chat memory for follow-ups, `/ask` page (EN/TH)
- [x] Evaluation, retrieval: plain RAG vs. RAG + time filter vs. temporal GraphRAG on 30 questions (hit@1 0.83 → 1.00, results in window 36% → 100%)
- [ ] Evaluation, answers: RAGAS (faithfulness, answer relevance)
- [x] Feature 4 · Brief: LangGraph workflow with a number check, one brief per day in Postgres, collector job after 07:00 (UTC+7), `/brief` page with archive (EN/TH)
- [x] Thai brief quality: drift check with protected names, English fallback, translated graph facts

### Known limits

- **Feeds**: CoinDesk sometimes answers `429` (too many requests); the next run catches up. Decrypt posts less often, so quiet hours are normal.
- **Thai translation**: Typhoon can still misspell transliterated names that are not in the protected list (e.g. "MicroStrategy" → "ไมโครสเตรทีกี"). Lines that fail the drift check stay in English (about 4 of 54 lines on 9–14 Dec 2026).
- **Ask follow-ups** add one LLM call (about 10 s on a local GPU) to rewrite the question; single questions are not slower. Memory lives in the page only and is lost on reload.
- The top navigation labels (News, Options, Ask, Brief) stay in English in Thai mode.

> Research tool, not investment advice.
