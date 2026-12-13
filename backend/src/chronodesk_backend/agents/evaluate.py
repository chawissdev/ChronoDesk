"""Compare the three retrieval modes on eval/questions.csv.

    uv run chronodesk-eval            # prints a table, writes eval/results.md and eval/results.csv

For each question the time window is parsed from the question itself (as in the app),
with "now" fixed to EVAL_NOW so relative words ("yesterday", "on Friday") stay stable.
Scores are per story (articles about the same event count once):

- hit@1:      the first result is an expected story
- recall@3/k: share of the expected stories found in the top 3 / top k
- MRR:        1 / rank of the first expected story (0 if none)
- in-window:  share of the top k articles published on the asked days (gold window);
              the rest are older or newer news that can mislead the answer
- window:     the parsed window matches the gold days (time_from..time_to, Asia/Bangkok)

This scores retrieval only. Answer quality (RAGAS faithfulness etc.) is a later step.
"""

import argparse
import csv
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import select

from chronodesk_backend.agents.retrieve import retrieve
from chronodesk_backend.agents.timeparse import BKK, TimeWindow, resolve_window
from chronodesk_backend.config import ASK_DEFAULT_DAYS, ASK_TOP_K
from chronodesk_backend.db import articles, engine

EVAL_NOW = datetime(2026, 12, 14, 9, 0, tzinfo=BKK)  # a Monday; the data covers Dec 9-13
MODES = ("vanilla", "time", "graph")
EVAL_DIR = Path(__file__).resolve().parents[4] / "eval"


def story_scores(found: list[int], expected: set[int], k: int) -> dict[str, float]:
    """found: story ids in rank order (may repeat), expected: gold story ids."""

    def recall(n: int) -> float:
        return len(expected & set(found[:n])) / len(expected) if expected else 0.0

    first = next((i for i, s in enumerate(found, 1) if s in expected), None)
    return {
        "hit1": 1.0 if found[:1] and found[0] in expected else 0.0,
        "recall3": recall(3),
        "recall": recall(k),
        "mrr": 1 / first if first else 0.0,
    }


def window_matches(w: TimeWindow, first: date, last: date) -> bool:
    if w.start is None or w.end is None:
        return False
    start = datetime(first.year, first.month, first.day, tzinfo=BKK)
    end = datetime(last.year, last.month, last.day, tzinfo=BKK) + timedelta(days=1)
    return w.start == start and min(w.end, EVAL_NOW) == min(end, EVAL_NOW)


def gold_window(q: dict) -> tuple[datetime, datetime]:
    first, last = date.fromisoformat(q["time_from"]), date.fromisoformat(q["time_to"])
    return datetime(first.year, first.month, first.day, tzinfo=BKK), datetime(last.year, last.month, last.day, tzinfo=BKK) + timedelta(days=1)


def load_questions(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["urls"] = [u.strip() for u in r["expected_sources"].split("|") if u.strip()]
    return rows


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--questions", type=Path, default=EVAL_DIR / "questions.csv")
    p.add_argument("-k", type=int, default=ASK_TOP_K)
    args = p.parse_args()

    questions = load_questions(args.questions)
    with engine.connect() as conn:
        story_of_url = {r.url: r.cluster_id or r.id for r in conn.execute(select(articles.c.url, articles.c.id, articles.c.cluster_id))}
        story_of_id = {r.id: r.cluster_id or r.id for r in conn.execute(select(articles.c.id, articles.c.cluster_id))}
    missing = [u for q in questions for u in q["urls"] if u not in story_of_url]
    if missing:
        raise SystemExit(f"{len(missing)} expected URLs are not in the database, e.g. {missing[0]}")

    per_q: list[dict] = []
    for q in questions:
        window = resolve_window(q["question"], EVAL_NOW, default_days=ASK_DEFAULT_DAYS)
        expected = {story_of_url[u] for u in q["urls"]}
        gold_start, gold_end = gold_window(q)
        row = {"id": q["id"], "window_ok": window_matches(window, date.fromisoformat(q["time_from"]), date.fromisoformat(q["time_to"]))}
        for mode in MODES:
            w = TimeWindow(None, None, "none") if mode == "vanilla" else window
            found = retrieve(q["question"], w, mode, k=args.k).articles[: args.k]
            s = story_scores([story_of_id[a["id"]] for a in found], expected, args.k)
            s["in_window"] = sum(gold_start <= a["published_at"] < gold_end for a in found) / max(len(found), 1)
            row.update({f"{mode}_{m}": v for m, v in s.items()})
        per_q.append(row)
        print(q["id"], "window ok" if row["window_ok"] else "WINDOW MISS", {m: round(row[f"{m}_recall"], 2) for m in MODES})

    n = len(per_q)
    metrics = ("hit1", "recall3", "recall", "mrr", "in_window")
    summary = {m: {x: sum(r[f"{m}_{x}"] for r in per_q) / n for x in metrics} for m in MODES}
    window_acc = sum(r["window_ok"] for r in per_q) / n

    lines = [
        f"# Ask retrieval eval ({n} questions, k={args.k}, now={EVAL_NOW:%Y-%m-%d %H:%M} Asia/Bangkok)",
        "",
        f"Time window parsed correctly: {window_acc:.0%}",
        "",
        f"| Mode | hit@1 | recall@3 | recall@{args.k} | MRR | in-window@{args.k} |",
        "|---|---|---|---|---|---|",
        *[f"| {m} | {s['hit1']:.2f} | {s['recall3']:.2f} | {s['recall']:.2f} | {s['mrr']:.2f} | {s['in_window']:.0%} |" for m, s in summary.items()],
    ]
    print("\n".join(lines))
    (EVAL_DIR / "results.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    with (EVAL_DIR / "results.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(per_q[0]), lineterminator="\n")
        w.writeheader()
        w.writerows({k: round(v, 3) if isinstance(v, float) else v for k, v in r.items()} for r in per_q)


if __name__ == "__main__":
    main()
