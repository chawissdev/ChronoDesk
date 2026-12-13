from chronodesk_backend.enrich.tagger import ArticleTags, normalize_coins


def test_names_become_tickers():
    assert normalize_coins(["Bitcoin", "ether", "$sol"]) == ["BTC", "ETH", "SOL"]


def test_duplicates_and_junk_are_dropped():
    assert normalize_coins(["BTC", "bitcoin", "", "not a coin!", "X"]) == ["BTC"]


def test_at_most_five_coins():
    assert len(normalize_coins(["BTC", "ETH", "SOL", "XRP", "ADA", "DOGE"])) == 5


def test_model_output_is_cleaned():
    tags = ArticleTags(
        summary="  Two   sentences.\n Here. ",
        coins=["Bitcoin"],
        sentiment="neutral",
        event_type="market",
    )
    assert tags.summary == "Two sentences. Here."
    assert tags.coins == ["BTC"]
