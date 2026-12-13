"""Step 2: translate the title and the English summary into Thai.

Uses TRANSLATE_MODEL (Typhoon Translate). Title and summary are translated
separately: in tests, sending both at once made models drop a line.
Every result goes through check_translation(); a bad one is retried, then
LLM_MODEL is tried, and if all fail the site simply shows English.
"""

import logging
import re
from datetime import datetime, timezone

from sqlalchemy import select, update

from chronodesk_backend.config import ENRICH_BATCH, LLM_MODEL, TRANSLATE_MODEL
from chronodesk_backend.db import articles, engine
from chronodesk_backend.llm import get_chat_model

log = logging.getLogger(__name__)

MAX_ATTEMPTS = 3

# Scripts that must never appear in a Thai translation (seen in tests: a Russian word).
_FOREIGN = re.compile(r"[Ѐ-ӿ؀-ۿ぀-ヿ一-鿿가-힯]")
_THAI = re.compile(r"[฀-๿]")
_LETTER = re.compile(r"[A-Za-z฀-๿]")
_PREFIX = re.compile(r"^\s*(คำแปล|แปล|Translation|Thai)\s*[:：]\s*", re.IGNORECASE)

FALLBACK_SYSTEM = (
    "Translate the user's crypto news text into natural Thai. Keep tickers (BTC, ETH), "
    "company and product names, and terms like ETF, DeFi, staking in English. "
    "Output only the translation."
)


def check_translation(source: str, thai: str) -> str | None:
    """Return why a translation is bad, or None if it looks fine."""
    if not thai.strip():
        return "empty"
    if _FOREIGN.search(thai):
        return "foreign script"
    letters = _LETTER.findall(thai)
    if not letters or len(_THAI.findall(thai)) / len(letters) < 0.3:
        return "not Thai"
    ratio = len(thai) / max(len(source), 1)
    if ratio < 0.4:
        return f"too short ({ratio:.2f})"  # a line was probably dropped
    if ratio > 3.0:
        return f"too long ({ratio:.2f})"
    return None


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", _PREFIX.sub("", text)).strip()


def translate_th(text: str) -> str | None:
    """English -> Thai, or None if no attempt passed the check."""
    attempts = [
        (TRANSLATE_MODEL, 0.1, None),
        (TRANSLATE_MODEL, 0.5, None),
        (LLM_MODEL, 0.1, FALLBACK_SYSTEM),
    ]
    for model, temperature, system in attempts:
        think = False if model == LLM_MODEL else None
        llm = get_chat_model(model=model, temperature=temperature, think=think)
        if system:
            messages = [("system", system), ("human", text)]
        else:  # Typhoon Translate expects this exact instruction, no system prompt
            messages = [("human", f"Translate the following text into Thai.\n\n{text}")]
        thai = _clean(llm.invoke(messages).content)
        problem = check_translation(text, thai)
        if problem is None:
            return thai
        log.info("translate: %s rejected (%s): %.60s", model, problem, thai)
    return None


def translate_pending(limit: int = ENRICH_BATCH) -> dict[str, int]:
    """Translate up to `limit` tagged articles. Returns {'ok': n, 'failed': n}."""
    a = articles.c
    with engine.connect() as conn:
        rows = conn.execute(
            select(a.id, a.title, a.summary)
            .where(
                a.enriched_at.is_not(None),
                a.translated_at.is_(None),
                a.translate_attempts < MAX_ATTEMPTS,
            )
            .order_by(a.published_at.desc())
            .limit(limit)
        ).all()

    ok = failed = 0
    for r in rows:
        values: dict = {}
        try:
            title_th = translate_th(r.title)
            summary_th = translate_th(r.summary) if r.summary else None
            if title_th and (summary_th or not r.summary):
                values = {
                    "title_th": title_th,
                    "summary_th": summary_th,
                    "translated_at": datetime.now(timezone.utc),
                }
        except Exception as exc:
            log.warning("translate: article %s failed: %s", r.id, exc)
        if values:
            ok += 1
        else:
            failed += 1
        with engine.begin() as conn:
            conn.execute(
                update(articles)
                .where(a.id == r.id)
                .values(**values, translate_attempts=a.translate_attempts + 1)
            )
    return {"ok": ok, "failed": failed}
