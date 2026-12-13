from datetime import date, datetime, timezone

from chronodesk_backend.api.routes import summarize_expiry

AT = datetime(2026, 12, 13, 8, tzinfo=timezone.utc)
EXPIRY = date(2026, 12, 14)


def row(strike, kind, oi, iv=50.0, volume=1.0, price=100.0):
    return {
        "expiry": EXPIRY,
        "strike": strike,
        "option_type": kind,
        "open_interest": oi,
        "volume": volume,
        "mark_iv": iv,
        "underlying_price": price,
    }


def test_summarize_expiry_headline_numbers():
    rows = [
        row(90, "P", 5, iv=60), row(90, "C", 1, iv=60),
        row(100, "P", 5, iv=50), row(100, "C", 5, iv=50),
        row(110, "P", 0, iv=55), row(110, "C", 10, iv=55),
    ]
    head = summarize_expiry(EXPIRY, rows, AT)
    assert head["days_to_expiry"] == 1.0
    assert head["call_oi"] == 16 and head["put_oi"] == 10
    assert head["put_call_ratio"] == 0.625
    assert head["oi_usd"] == 26 * 100
    assert head["call_volume"] == 3 and head["put_volume"] == 3
    assert head["atm_iv"] == 50
    # At 90: calls pay 0, puts pay 5*10 = 50. At 100: calls 1*10, puts 0 -> 10.
    # At 110: calls 1*20 + 5*10 = 70. Lowest payout is at 100.
    assert head["max_pain"] == 100
