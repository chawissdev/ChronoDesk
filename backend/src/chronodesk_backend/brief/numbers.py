"""Number check for the brief: every number the model writes must come from our data.

The model sees our news summaries, dated facts and options numbers. A sentence it
writes passes only if each number in it matches a number in that data, allowing
the rounding the model chose: "$46K" matches 46,350 (written to the nearest
thousand), "$5 million" matches $5.2 million, but "$50K" does not match 46,350.

Works on English and Thai text ("1.2 billion", "$571M", "92%", "5.2 ล้าน",
"1.2 พันล้าน"). Dates, years, times and [n] citation marks are not counted.
"""

import re
from dataclasses import dataclass

_SCALE_WORDS: dict[str, float] = {
    "k": 1e3, "thousand": 1e3,
    "m": 1e6, "mn": 1e6, "mln": 1e6, "million": 1e6, "millions": 1e6,
    "b": 1e9, "bn": 1e9, "billion": 1e9, "billions": 1e9,
    "t": 1e12, "tn": 1e12, "trillion": 1e12,
    # Thai, longest first in the pattern below
    "ล้านล้าน": 1e12, "พันล้าน": 1e9, "หมื่นล้าน": 1e10, "แสนล้าน": 1e11,
    "ล้าน": 1e6, "แสน": 1e5, "หมื่น": 1e4, "พัน": 1e3,
}  # fmt: skip
_THAI_SCALES = sorted((w for w in _SCALE_WORDS if not w.isascii()), key=len, reverse=True)
_EN_SCALES = r"thousand|millions?|billions?|trillion|mln|mn|bn|tn|[kmbt]"

_NUMBER = re.compile(
    r"(?<![\w.,])"  # not the middle of a word or number ("Web3", "v2")
    r"(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?"  # 46,350 · 5.2 · 92
    r"(?:\s?(" + _EN_SCALES + r")(?![A-Za-z])|\s?(" + "|".join(_THAI_SCALES) + r"))?"
    r"(?![A-Za-z0-9])",
    re.IGNORECASE,
)

_MONTHS_EN = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?"
_MONTHS_TH = (
    r"(?:ม\.ค\.|ก\.พ\.|มี\.ค\.|เม\.ย\.|พ\.ค\.|มิ\.ย\.|ก\.ค\.|ส\.ค\.|ก\.ย\.|ต\.ค\.|พ\.ย\.|ธ\.ค\.|"
    r"มกราคม|กุมภาพันธ์|มีนาคม|เมษายน|พฤษภาคม|มิถุนายน|กรกฎาคม|สิงหาคม|กันยายน|ตุลาคม|พฤศจิกายน|ธันวาคม)"
)
_NOT_AMOUNTS = [
    re.compile(r"\[\d{1,2}\]"),  # citation marks
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),  # 2026-12-11
    re.compile(r"\b\d{1,2}:\d{2}\b"),  # 07:00
    re.compile(rf"\b{_MONTHS_EN}\s+\d{{1,2}}(?:st|nd|rd|th)?\b", re.I),  # Dec 11
    re.compile(rf"\b\d{{1,2}}(?:st|nd|rd|th)?\s+{_MONTHS_EN}(?![a-z])", re.I),  # 11 December
    re.compile(rf"\d{{1,2}}\s*{_MONTHS_TH}"),  # 11 ธ.ค.
    # years, also the Thai Buddhist era (2569); not "$2,500", "2500 BTC" or "2000%"
    re.compile(
        r"(?<![\d,.$])(?:19|20|25)\d{2}(?![\d,.%])(?!\s?(?:[kmbt]\b|thousand|million|billion|btc|eth|usd|ดอลลาร์|ล้าน|พัน|หมื่น|แสน|บาท))",
        re.I,
    ),
]
_THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")

# Numbers any brief may use: the window is 24 hours.
ALWAYS_OK = (24.0,)


@dataclass(frozen=True)
class Num:
    value: float
    tol: float  # half a unit of the last digit written: "46K" -> 500, "5.2 million" -> 50,000
    text: str


def find_numbers(text: str) -> list[Num]:
    """Amounts, counts and percentages in the text, with how precisely each was written."""
    clean = text.translate(_THAI_DIGITS)
    for pat in _NOT_AMOUNTS:
        clean = pat.sub(" ", clean)
    out = []
    for m in _NUMBER.finditer(clean):
        whole, frac, en_scale, th_scale = m.groups()
        scale = _SCALE_WORDS[(en_scale or th_scale or "").lower()] if (en_scale or th_scale) else 1.0
        number = float(whole.replace(",", "") + (f".{frac}" if frac else ""))
        unit = 10 ** -(len(frac) if frac else 0)
        out.append(Num(number * scale, unit * scale / 2 + abs(number * scale) * 1e-9, m[0].strip()))
    return out


def values_in(texts: list[str]) -> set[float]:
    """Every number found in our own data texts (summaries, titles, facts)."""
    return {n.value for t in texts if t for n in find_numbers(t)}


def matches(n: Num, allowed: set[float] | list[float]) -> bool:
    return any(abs(n.value - v) <= n.tol for v in allowed)


def unverified(text: str, allowed: set[float] | list[float]) -> list[str]:
    """Numbers in `text` that are not in `allowed` (empty list = the text passes)."""
    pool = set(allowed) | set(ALWAYS_OK)
    return [n.text for n in find_numbers(text) if not matches(n, pool)]


def same_numbers(english: str, thai: str) -> bool:
    """A translation keeps the numbers: every number in the Thai text is one from the
    English text (rounding allowed both ways), and none of the English amounts is lost."""
    en, th = find_numbers(english), find_numbers(thai)
    for t in th:
        if not any(abs(t.value - e.value) <= max(t.tol, e.tol) for e in en):
            return False
    for e in en:
        if not any(abs(t.value - e.value) <= max(t.tol, e.tol) for t in th):
            return False
    return True
