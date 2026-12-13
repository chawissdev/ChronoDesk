from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

# Shared settings live in ChronoDesk/.env (the repo root).
load_dotenv(Path(__file__).resolve().parents[3] / ".env")

app = FastAPI(title="ChronoDesk API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict:
    # Store and return times in UTC; the frontend converts to Thai time.
    return {"status": "ok", "time_utc": datetime.now(timezone.utc).isoformat()}
