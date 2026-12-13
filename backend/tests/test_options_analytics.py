from datetime import date, datetime, timedelta, timezone

import pytest

from chronodesk_backend.options.analytics import (
    atm_iv,
    days_to_expiry,
    max_pain,
    pain_curve,
    pick_baseline,
    put_call_ratio,
    smile,
    strike_table,
)

T0 = datetime(2026, 12, 13, 16, tzinfo=timezone.utc)


def k(strike, call_oi=0.0, put_oi=0.0):
    return {"strike": strike, "call_oi": call_oi, "put_oi": put_oi}


def test_pain_curve_matches_hand_calculation():
    strikes = [k(90, call_oi=10), k(100, call_oi=5, put_oi=5), k(110, put_oi=10)]
    # At 90: calls pay 0; puts pay 5*(100-90) + 10*(110-90) = 250
    # At 100: calls pay 10*10 = 100; puts pay 10*10 = 100 -> 200
    # At 110: calls pay 10*20 + 5*10 = 250; puts pay 0
    assert [p["payout_usd"] for p in pain_curve(strikes)] == [250, 200, 250]
    assert max_pain(strikes) == 100


def test_max_pain_moves_toward_heavy_put_side():
    # Many puts at 120 means buyers win a lot unless price ends high.
    strikes = [k(100, call_oi=1), k(110, call_oi=1), k(120, put_oi=50)]
    assert max_pain(strikes) == 120


def test_max_pain_tie_goes_to_lower_strike_and_empty_is_none():
    assert max_pain([k(100), k(110)]) is None
    assert max_pain([k(100, call_oi=1, put_oi=1), k(110, call_oi=1, put_oi=1)]) == 100


def test_put_call_ratio():
    assert put_call_ratio(50, 100) == 0.5
    assert put_call_ratio(1, 3) == 0.333
    assert put_call_ratio(5, 0) is None


def test_days_to_expiry_counts_to_0800_utc_and_never_negative():
    assert days_to_expiry(date(2026, 12, 14), T0) == pytest.approx(16 / 24)
    assert days_to_expiry(date(2026, 12, 13), T0) == 0.0


def opt(strike, kind, iv):
    return {"strike": strike, "option_type": kind, "mark_iv": iv}


def test_smile_uses_out_of_the_money_side_and_skips_missing_iv():
    rows = [
        opt(90, "P", 60), opt(90, "C", 61),
        opt(100, "P", 50), opt(100, "C", 52),
        opt(110, "C", 55), opt(110, "P", 0),  # 0 = no quote
    ]
    curve = smile(rows, underlying=95)
    assert [(p["strike"], p["iv"]) for p in curve] == [(90, 60), (100, 52), (110, 55)]
    assert curve[2]["put_iv"] is None


def test_atm_iv_interpolates_and_clamps():
    curve = [{"strike": 90, "iv": 60}, {"strike": 100, "iv": 50}]
    assert atm_iv(curve, 95) == 55
    assert atm_iv(curve, 80) == 60
    assert atm_iv(curve, 120) == 50
    assert atm_iv([], 100) is None


def test_baseline_prefers_24h_old_snapshot_else_oldest():
    times = [T0 - timedelta(hours=h) for h in (0, 1, 2, 25, 30)]
    assert pick_baseline(times, T0) == T0 - timedelta(hours=25)
    short = [T0 - timedelta(hours=h) for h in (0, 1, 2)]
    assert pick_baseline(short, T0) == T0 - timedelta(hours=2)
    assert pick_baseline([T0], T0) is None


def test_strike_table_merges_call_and_put_rows():
    rows = [
        {"strike": 100, "option_type": "C", "open_interest": 3, "volume": 1},
        {"strike": 100, "option_type": "P", "open_interest": 4, "volume": None},
        {"strike": 90, "option_type": "P", "open_interest": None, "volume": 2},
    ]
    assert strike_table(rows) == [
        {"strike": 90, "call_oi": 0.0, "put_oi": 0.0, "call_volume": 0.0, "put_volume": 2},
        {"strike": 100, "call_oi": 3, "put_oi": 4, "call_volume": 1, "put_volume": 0.0},
    ]
