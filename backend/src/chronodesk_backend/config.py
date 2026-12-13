"""Settings loaded from the repo-root .env file (or real environment variables)."""

import os
from pathlib import Path

from dotenv import load_dotenv

# backend/src/chronodesk_backend/config.py -> repo root is 3 levels up.
REPO_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(REPO_ROOT / ".env")

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql+psycopg://chronodesk@localhost:5432/chronodesk"
)

# Polite identification for RSS sites and APIs.
USER_AGENT = "ChronoDesk/0.1 (+https://github.com/chawissdev/ChronoDesk)"

NEWS_INTERVAL_MINUTES = int(os.environ.get("NEWS_INTERVAL_MINUTES", "20"))

# --- Data retention ---
# Options snapshots: keep every hourly snapshot for this many days; older days keep
# one snapshot per day (the one nearest 08:00 UTC, Deribit's settlement time).
# News articles are never deleted.
OPTIONS_HOURLY_DAYS = int(os.environ.get("OPTIONS_HOURLY_DAYS", "30"))
OPTIONS_DAILY_HOUR_UTC = 8

# --- LLM (Ollama) ---
# Local Ollama by default. For Ollama Cloud set OLLAMA_BASE_URL=https://ollama.com
# and OLLAMA_API_KEY (needs a paid plan or credits).
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_API_KEY = os.environ.get("OLLAMA_API_KEY") or None
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen3.5:9b")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "qwen3-embedding:0.6b")
# English -> Thai translation (Typhoon by SCB 10X). Chosen after comparing
# qwen3.5:9b, gemma4:e4b and this model on real articles.
TRANSLATE_MODEL = os.environ.get("TRANSLATE_MODEL", "scb10x/typhoon-translate1.5-4b")

# --- Enrichment (Feature 1) ---
ENRICH_INTERVAL_MINUTES = int(os.environ.get("ENRICH_INTERVAL_MINUTES", "5"))
ENRICH_BATCH = int(os.environ.get("ENRICH_BATCH", "20"))
# Two articles whose embeddings are at least this similar (cosine) and were
# published within DEDUPE_WINDOW_HOURS of each other count as the same story.
DEDUPE_THRESHOLD = float(os.environ.get("DEDUPE_THRESHOLD", "0.80"))
DEDUPE_WINDOW_HOURS = int(os.environ.get("DEDUPE_WINDOW_HOURS", "48"))

# --- Knowledge graph (Feature 3) ---
# Neo4j holds a copy built from Postgres (articles, coins, entities, dated facts),
# so it can always be rebuilt: uv run chronodesk-graph --rebuild
NEO4J_URI = os.environ.get("NEO4J_URI", "bolt://localhost:7687")
NEO4J_USER = os.environ.get("NEO4J_USER", "neo4j")
NEO4J_PASSWORD = os.environ.get("NEO4J_PASSWORD", "")

# --- Ask (Feature 3) ---
ASK_TOP_K = int(os.environ.get("ASK_TOP_K", "6"))  # articles given to the model
ASK_DEFAULT_DAYS = int(os.environ.get("ASK_DEFAULT_DAYS", "7"))  # when the question names no time

# --- Brief (Feature 4) ---
# One market brief per day, written at BRIEF_HOUR_BKK (Asia/Bangkok) about the 24 hours
# before it. The collector runs it a couple of minutes after the hour, once the
# hourly options snapshot is saved.
BRIEF_HOUR_BKK = int(os.environ.get("BRIEF_HOUR_BKK", "7"))
BRIEF_TOP_STORIES = int(os.environ.get("BRIEF_TOP_STORIES", "5"))
BRIEF_MAX_FACTS = int(os.environ.get("BRIEF_MAX_FACTS", "6"))
