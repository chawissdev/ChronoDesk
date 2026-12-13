from datetime import datetime, timedelta, timezone

from chronodesk_backend.api.routes import group_stories

T0 = datetime(2026, 12, 13, 12, tzinfo=timezone.utc)


def row(id, source, minutes, cluster_id=None, summary="s", coins=None):
    return {
        "id": id,
        "url": f"https://example.com/{id}",
        "source": source,
        "title": f"title {id}",
        "title_th": None,
        "summary": summary,
        "summary_th": None,
        "coins": coins or [],
        "sentiment": "neutral",
        "event_type": "market",
        "cluster_id": cluster_id,
        "published_at": T0 + timedelta(minutes=minutes),
    }


def test_cluster_becomes_one_story_led_by_first_report():
    rows = [
        row(2, "The Block", 30, cluster_id=1, coins=["ETH"]),
        row(1, "CoinDesk", 0, cluster_id=1, coins=["BTC"]),
        row(3, "CoinDesk", 60, cluster_id=1),
    ]
    [story] = group_stories(rows)
    assert story["id"] == 1
    assert story["title"] == "title 1"
    assert story["coins"] == ["BTC", "ETH"]
    assert story["source_count"] == 2  # CoinDesk twice counts once
    assert story["article_count"] == 3
    assert story["updated_at"] == T0 + timedelta(minutes=60)


def test_unclustered_articles_are_separate_and_newest_first():
    stories = group_stories([row(1, "CoinDesk", 0), row(2, "Decrypt", 90)])
    assert [s["id"] for s in stories] == [2, 1]


def test_lead_skips_articles_without_summary():
    rows = [row(1, "CoinDesk", 0, cluster_id=1, summary=None), row(2, "Decrypt", 5, cluster_id=1)]
    assert group_stories(rows)[0]["title"] == "title 2"
