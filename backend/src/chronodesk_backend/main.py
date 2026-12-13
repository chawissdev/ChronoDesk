from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

import chronodesk_backend.config  # noqa: F401  (loads the repo-root .env first)
from chronodesk_backend.api.routes import router

app = FastAPI(title="ChronoDesk API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.get("/health")
def health() -> dict:
    # Store and return times in UTC; the frontend converts to Thai time.
    return {"status": "ok", "time_utc": datetime.now(timezone.utc).isoformat()}
