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
