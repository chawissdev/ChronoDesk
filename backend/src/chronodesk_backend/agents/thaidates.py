"""Dates in Thai answers, written the way the site writes them: "11 ธ.ค. 2026".

Thai month abbreviations with Gregorian (C.E.) years, never Buddhist-era years (2569),
so the answer matches every other date on the page. The answer prompt asks for this;
fix_thai_dates() cleans up what the model still writes differently:

    2026-12-11          -> 11 ธ.ค. 2026
    December 11, 2026   -> 11 ธ.ค. 2026      (English month names)
    11 ธันวาคม 2569     -> 11 ธ.ค. 2026      (full Thai name, Buddhist year)
    พ.ศ. 2569 / ปี 2569 -> 2026 / ปี 2026
"""

import re
from datetime import date

TH_ABBR = ["", "ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.", "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค."]
TH_FULL = ["", "มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน", "กรกฎาคม", "สิงหาคม",
           "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"]  # fmt: skip
TH_WEEKDAY = ["จันทร์", "อังคาร", "พุธ", "พฤหัสบดี", "ศุกร์", "เสาร์", "อาทิตย์"]
EN_MONTHS = {m: i for i, ms in enumerate(
    [[], ["jan", "january"], ["feb", "february"], ["mar", "march"], ["apr", "april"], ["may"], ["jun", "june"],
     ["jul", "july"], ["aug", "august"], ["sep", "sept", "september"], ["oct", "october"], ["nov", "november"],
     ["dec", "december"]]) for m in ms}  # fmt: skip

_TH_MONTH = "|".join(re.escape(m) for m in sorted(TH_ABBR[1:] + TH_FULL[1:], key=len, reverse=True))
_EN_MONTH = "|".join(sorted(EN_MONTHS, key=len, reverse=True))
_BE_TO_CE = 543


def th_day(d: date, weekday: bool = False) -> str:
    """date(2026, 12, 11) -> '11 ธ.ค. 2026' (or 'ศุกร์ 11 ธ.ค. 2026')."""
    text = f"{d.day} {TH_ABBR[d.month]} {d.year}"
    return f"{TH_WEEKDAY[d.weekday()]} {text}" if weekday else text


def _year(y: str) -> int:
    n = int(y)
    return n - _BE_TO_CE if n >= 2400 else n


def fix_thai_dates(text: str) -> str:
    # ISO dates
    def iso(m: re.Match) -> str:
        try:
            return th_day(date(int(m[1]), int(m[2]), int(m[3])))
        except ValueError:
            return m[0]

    text = re.sub(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)", iso, text)

    # English month names: "December 11, 2026", "Dec 11", "11 December 2026"
    def en_md(m: re.Match) -> str:
        month = EN_MONTHS[m[1].lower().rstrip(".")]
        year = f" {_year(m[3])}" if m[3] else ""
        return f"{int(m[2])} {TH_ABBR[month]}{year}"

    def en_dm(m: re.Match) -> str:
        month = EN_MONTHS[m[2].lower().rstrip(".")]
        year = f" {_year(m[3])}" if m[3] else ""
        return f"{int(m[1])} {TH_ABBR[month]}{year}"

    text = re.sub(rf"\b({_EN_MONTH})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?(?:,?\s+(\d{{4}}))?\b", en_md, text, flags=re.I)
    text = re.sub(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+({_EN_MONTH})\.?(?:,?\s+(\d{{4}}))?\b", en_dm, text, flags=re.I)

    # Thai day + month (+ era + year): full names -> abbreviations, Buddhist -> Gregorian years
    def th(m: re.Match) -> str:
        name = m[2]
        month = TH_FULL.index(name) if name in TH_FULL else TH_ABBR.index(name)
        year = f" {_year(m[3])}" if m[3] else ""
        return f"{int(m[1])} {TH_ABBR[month]}{year}"

    text = re.sub(rf"(?<!\d)(\d{{1,2}})\s*({_TH_MONTH})(?:\s*(?:พ\.ศ\.|ค\.ศ\.)?\s*(\d{{4}})(?!\d))?", th, text)
    # a lone era mark: "พ.ศ. 2569" -> "2026", "ค.ศ. 2026" -> "2026", "ปี 2569" -> "ปี 2026"
    text = re.sub(r"(?:พ\.ศ\.|ค\.ศ\.)\s*(\d{4})(?!\d)", lambda m: str(_year(m[1])), text)
    text = re.sub(r"ปี\s*(25[5-9]\d)(?!\d)", lambda m: f"ปี {_year(m[1])}", text)
    return text
