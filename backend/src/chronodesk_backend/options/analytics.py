"""Feature 2 maths: plain functions over one snapshot of option rows.

No database access here, so every number the site shows can be unit-tested.
Units: open interest is in contracts, and one Deribit BTC option is 1 BTC.
"""

from bisect import bisect_left
from datetime import date, datetime, time, timedelta, timezone

# Deribit options settle at 08:00 UTC on the expiry date.
SETTLEMENT_TIME = time(8, 0, tzinfo=timezone.utc)


def days_to_expiry(expiry: date, at: datetime) -> float:
    """Days (with fractions) from `at` until settlement; never below 0."""
    settle = datetime.combine(expiry, SETTLEMENT_TIME)
    return max((settle - at).total_seconds() / 86400, 0.0)


def put_call_ratio(put: float, call: float) -> float | None:
    """Put OI divided by call OI. Above 1 means more puts (protection) than calls."""
    return round(put / call, 3) if call else None


def pain_curve(strikes: list[dict]) -> list[dict]:
    """What option buyers would be paid, in USD, if BTC settled at each strike.

    `strikes` holds {"strike", "call_oi", "put_oi"}. Per contract (1 BTC) a call
    pays (price - strike) when the price ends above its strike, and a put pays
    (strike - price) when it ends below.
    """
    out = []
    for s in strikes:
        price = s["strike"]
        usd = sum(
            k["call_oi"] * max(price - k["strike"], 0) + k["put_oi"] * max(k["strike"] - price, 0)
            for k in strikes
        )
        out.append({"strike": price, "payout_usd": usd})
    return out


def max_pain(strikes: list[dict]) -> float | None:
    """The settlement price at which option buyers get the least money.

    Ties go to the lower strike. None when there is no open interest at all.
    """
    if not any(s["call_oi"] or s["put_oi"] for s in strikes):
        return None
    curve = pain_curve(strikes)
    return min(curve, key=lambda p: (p["payout_usd"], p["strike"]))["strike"]


def smile(rows: list[dict], underlying: float) -> list[dict]:
    """Implied volatility by strike for one expiry.

    `rows` hold {"strike", "option_type", "mark_iv"}. The headline `iv` uses the
    out-of-the-money side (puts below the price, calls above), the usual
    convention because those options trade the most.
    """
    by_strike: dict[float, dict] = {}
    for r in rows:
        iv = r["mark_iv"]
        if not iv:
            continue
        k = by_strike.setdefault(r["strike"], {"strike": r["strike"], "call_iv": None, "put_iv": None})
        k["call_iv" if r["option_type"] == "C" else "put_iv"] = iv

    out = []
    for k in sorted(by_strike.values(), key=lambda k: k["strike"]):
        otm = k["put_iv"] if k["strike"] < underlying else k["call_iv"]
        k["iv"] = otm if otm is not None else (k["call_iv"] or k["put_iv"])
        out.append(k)
    return out


def atm_iv(curve: list[dict], underlying: float) -> float | None:
    """IV at the current price, read off the smile by straight-line interpolation."""
    points = [(p["strike"], p["iv"]) for p in curve if p["iv"]]
    if not points:
        return None
    strikes = [k for k, _ in points]
    i = bisect_left(strikes, underlying)
    if i == 0:
        return points[0][1]
    if i == len(points):
        return points[-1][1]
    (k0, v0), (k1, v1) = points[i - 1], points[i]
    return round(v0 + (v1 - v0) * (underlying - k0) / (k1 - k0), 2)


def pick_baseline(times: list[datetime], latest: datetime, hours: int = 24) -> datetime | None:
    """The snapshot to compare `latest` with: the newest one at least `hours` old.

    While history is shorter than that, fall back to the oldest snapshot.
    None when `latest` is the only snapshot.
    """
    older = sorted(t for t in times if t < latest)
    if not older:
        return None
    cutoff = latest - timedelta(hours=hours)
    old_enough = [t for t in older if t <= cutoff]
    return old_enough[-1] if old_enough else older[0]


def strike_table(rows: list[dict]) -> list[dict]:
    """Merge call and put rows into one row per strike, sorted by strike."""
    strikes: dict[float, dict] = {}
    for r in rows:
        k = strikes.setdefault(
            r["strike"],
            {"strike": r["strike"], "call_oi": 0.0, "put_oi": 0.0, "call_volume": 0.0, "put_volume": 0.0},
        )
        side = "call" if r["option_type"] == "C" else "put"
        k[f"{side}_oi"] = r["open_interest"] or 0.0
        k[f"{side}_volume"] = r["volume"] or 0.0
    return sorted(strikes.values(), key=lambda k: k["strike"])
