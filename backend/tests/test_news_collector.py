"""RSS fetching: retries, conditional GET, non-feed pages (no network, no database)."""

import httpx
import pytest

from chronodesk_backend.collectors import news

RSS = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
<item><title>BTC rises</title><link>https://example.com/a?utm=x</link>
<pubDate>Mon, 14 Dec 2026 10:24:52 +0000</pubDate><description>&lt;p&gt;Hi&lt;/p&gt;</description></item>
</channel></rss>"""
URL = "https://example.com/rss.xml"


@pytest.fixture(autouse=True)
def _reset():
    news._validators.clear()
    news._failures.clear()


def client(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_parses_items_and_remembers_validators():
    c = client(lambda req: httpx.Response(200, content=RSS, headers={"ETag": '"v1"'}))
    rows, validators = news.fetch_feed(c, "X", URL, sleep=lambda s: None)
    assert rows[0]["url"] == "https://example.com/a" and rows[0]["title"] == "BTC rises"
    assert rows[0]["rss_summary"] == "Hi"
    assert validators == {"etag": '"v1"'}


def test_conditional_get_304_means_nothing_new():
    seen = {}

    def handler(req):
        seen.update(req.headers)
        return httpx.Response(304)

    news._validators[URL] = {"etag": '"v1"', "last_modified": "Mon, 14 Dec 2026 10:00:00 GMT"}
    rows, validators = news.fetch_feed(client(handler), "X", URL, sleep=lambda s: None)
    assert rows == [] and validators == {}
    assert seen["if-none-match"] == '"v1"' and "if-modified-since" in seen


def test_retries_once_after_429_with_retry_after():
    calls, waits = [], []

    def handler(req):
        calls.append(1)
        return httpx.Response(429, headers={"Retry-After": "7"}) if len(calls) == 1 else httpx.Response(200, content=RSS)

    rows, _ = news.fetch_feed(client(handler), "X", URL, sleep=waits.append)
    assert len(calls) == 2 and waits == [7.0] and len(rows) == 1


def test_gives_up_after_second_429():
    with pytest.raises(news.FeedError, match="HTTP 429"):
        news.fetch_feed(client(lambda req: httpx.Response(429)), "X", URL, sleep=lambda s: None)


def test_html_bot_check_page_is_an_error_not_zero_articles():
    page = b"<!DOCTYPE html><html><body>Just a moment...</body></html>"
    c = client(lambda req: httpx.Response(200, content=page, headers={"content-type": "text/html"}))
    with pytest.raises(news.FeedError, match="not a feed"):
        news.fetch_feed(c, "X", URL, sleep=lambda s: None)


def test_network_error_retried_then_reported():
    def handler(req):
        raise httpx.ConnectError("boom")

    waits = []
    with pytest.raises(news.FeedError, match="network error"):
        news.fetch_feed(client(handler), "X", URL, sleep=waits.append)
    assert waits == [news.DEFAULT_RETRY_WAIT]


def test_retry_wait_is_capped():
    assert news.retry_wait(httpx.Response(429, headers={"Retry-After": "3600"})) == news.MAX_RETRY_WAIT
    assert news.retry_wait(httpx.Response(429)) == news.DEFAULT_RETRY_WAIT
