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

# --- LLM (Ollama) ---
# Local Ollama by default. For Ollama Cloud set OLLAMA_BASE_URL=https://ollama.com
# and OLLAMA_API_KEY (needs a paid plan or credits).
OLLAMA_BASE_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_API_KEY = os.environ.get("OLLAMA_API_KEY") or None
LLM_MODEL = os.environ.get("LLM_MODEL", "qwen3.5:9b")
EMBED_MODEL = os.environ.get("EMBED_MODEL", "qwen3-embedding:0.6b")
