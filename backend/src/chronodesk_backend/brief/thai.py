"""Safer English -> Thai for the brief: keep names in English and catch drifting sentences.

Typhoon Translate is good at Thai but sometimes
- turns names that are also English words into Thai words ("Ledger" -> "บัญชีรายชื่อ"),
- adds words that are not in the English ("Coinbase staking" -> "... ซื้อเหรียญบิตคอยน์ ..."),
- flips a key word ("sanctioned firm" -> "บริษัทที่ได้รับอนุญาต"),
- changes the currency ("$50K" -> "50,000 บาท").

translate_guarded() works in up to two passes:
1. plain translation, then drift_reasons() checks it;
2. if it drifts, the names are swapped for {0}, {1}, ... placeholders (the format the
   model kept best in tests), translated again, put back in English and checked again.
If both fail, the caller shows the English sentence.

Names to protect come from the knowledge graph (entity names of the brief's stories),
coin tickers, ALL-CAPS words and a few crypto terms that read better in English.
"""

import re
from collections.abc import Callable

# Crypto terms kept in English (the translator invents Thai words for them).
TERMS = ["staking", "stablecoin", "stablecoins", "ETF", "ETFs", "DeFi", "NFT", "NFTs", "airdrop", "Taproot"]

# Names the translator may write in Thai script: these spellings count as "kept".
THAI_ALIASES: dict[str, list[str]] = {
    "bitcoin": ["บิตคอยน์", "บิทคอยน์"],
    "btc": ["บิตคอยน์", "บิทคอยน์"],
    "ethereum": ["อีเธอเรียม", "อีเทอเรียม"],
    "eth": ["อีเธอเรียม", "อีเทอเรียม"],
    "solana": ["โซลานา"],
    "sol": ["โซลานา"],
    "monero": ["โมเนโร"],
    "tether": ["เทเธอร์"],
    "federal reserve": ["เฟด", "ธนาคารกลางสหรัฐ"],
    "fed": ["เฟด", "ธนาคารกลางสหรัฐ"],
    "united states": ["สหรัฐ"],
    "us": ["สหรัฐ"],
    "u.s": ["สหรัฐ"],
    "ai": ["ปัญญาประดิษฐ์"],
    "goldman sachs": ["โกลด์แมน แซคส์", "โกลด์แมน"],
    "sec": ["ก.ล.ต."],
}

# Only coins count as "added names": "Coinbase staking" -> "... บิตคอยน์ ..." is a new claim,
# while "Fed" -> "ธนาคารกลางสหรัฐฯ (เฟด)" just explains the name.
_COIN_NAMES = ["bitcoin", "btc", "ethereum", "eth", "solana", "sol", "monero", "tether"]
# Thai compounds that contain a country name but do not add one.
_COMPOUNDS = ["ดอลลาร์สหรัฐ", "ธนาคารกลางสหรัฐ"]

# Words that change the meaning when the translator invents them.
_THAI_TRADE = re.compile(r"ซื้อ|ขาย|เทรด")
_EN_TRADE = re.compile(r"\b(buy|bought|purchas|sell|sold|sale|trad|exchang|swap|dump|liquidat|short|long|market)", re.I)

# English key word -> Thai stems one of which must appear (kept short and conservative).
MEANING: list[tuple[re.Pattern, re.Pattern, str]] = [
    (re.compile(r"\bsanction", re.I), re.compile(r"คว่ำบาตร|มาตรการลงโทษ|sanction", re.I), "sanctioned"),
    (re.compile(r"\bhack", re.I), re.compile(r"แฮ็ก|แฮก|แฮ็ค|เจาะ|โจมตี|hack", re.I), "hack"),
    (re.compile(r"\bguilty\b", re.I), re.compile(r"ผิด|สารภาพ"), "guilty"),
    (re.compile(r"\binflows?\b", re.I), re.compile(r"ไหลเข้า|เงินเข้า|ทุนเข้า|inflow", re.I), "inflow"),
    (re.compile(r"\boutflows?\b", re.I), re.compile(r"ไหลออก|เงินออก|ถอน|outflow", re.I), "outflow"),
    (re.compile(r"\b(fell|falls?|drop(s|ped)?|dip(s|ped)?|plunge[sd]?|slid(e|es)?|declin)", re.I),
     re.compile(r"ร่วง|ลด|ลง|ดิ่ง|ต่ำ|ทรุด|หล่น"), "down move"),
    (re.compile(r"\b(rose|rises?|jump(s|ed)?|surge[sd]?|climb(s|ed)?|rall)", re.I),
     re.compile(r"เพิ่ม|ขึ้น|พุ่ง|ทะยาน|สูง|ดีด"), "up move"),
    (re.compile(r"\bban(s|ned)?\b", re.I), re.compile(r"ห้าม|แบน|ban", re.I), "ban"),
    (re.compile(r"\bapprov", re.I), re.compile(r"อนุมัติ|อนุญาต|ไฟเขียว|ผ่าน"), "approve"),
]  # fmt: skip

# Money: "$" / "dollar" must stay dollars, and baht may not appear out of nowhere.
_EN_USD = re.compile(r"\$|\bdollars?\b|\bUSD\b", re.I)
_TH_USD = re.compile(r"ดอลลาร์|\$|USD")
_EN_THB = re.compile(r"\bbaht\b|\bTHB\b|฿", re.I)
_TH_THB = re.compile(r"บาท")

MIN_RATIO, MAX_RATIO = 0.45, 2.2
_CAPS = re.compile(r"\b[A-Z][A-Z0-9]{1,9}s?\b")  # BTC, USDT, ETFs, A7
_THAI_CHAR = re.compile(r"[฀-๿]")
_PLACEHOLDER = re.compile(r"\{(\d{1,2})\}")


def _has(text: str, name: str) -> bool:
    """Is `name` in `text` as a whole word (case-insensitive)?"""
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(name)}(?![A-Za-z0-9])", text, re.I) is not None


def _kept(thai: str, term: str) -> bool:
    """Is the English term still in the Thai: as written, without a plural s ("ETFs" ->
    "ETF", Thai has no plural) or as a known Thai spelling."""
    key = term.lower().rstrip(".")
    singular = term[:-1] if len(term) > 3 and term.endswith("s") else None
    return (
        _has(thai, term)
        or (singular is not None and _has(thai, singular))
        or any(a in thai for a in THAI_ALIASES.get(key, []) + THAI_ALIASES.get((singular or "").lower(), []))
    )


def protected_terms(english: str, names: list[str]) -> list[str]:
    """The names, tickers and terms in `english` that must stay recognisable, longest first."""
    found: dict[str, str] = {}
    coins = [c.capitalize() for c in _COIN_NAMES if len(c) > 3]  # Bitcoin, Monero ... (Thai spelling allowed)
    for n in [*names, *TERMS, *coins]:
        n = n.strip()
        if len(n) >= 2 and _has(english, n):
            found.setdefault(n.lower(), n)
    for m in _CAPS.finditer(english):
        found.setdefault(m[0].lower(), m[0])
    terms = list(found.values())
    # drop a term inside a longer one ("Goldman" inside "Goldman Sachs")
    terms = [t for t in terms if not any(t != o and _has(o, t) for o in terms)]
    return sorted(terms, key=len, reverse=True)


def mask(english: str, terms: list[str]) -> tuple[str, list[str]]:
    """'Ledger fixed Taproot' -> ('{0} fixed {1}', ['Ledger', 'Taproot']) with the
    spelling used in the text."""
    kept: list[str] = []
    if not terms:
        return english, kept
    # one pass, longest name first, so numbers follow the reading order
    alternatives = "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True))
    pattern = re.compile(rf"(?<![A-Za-z0-9])(?:{alternatives})(?![A-Za-z0-9])", re.I)

    def swap(m: re.Match) -> str:
        if m[0] not in kept:
            kept.append(m[0])
        return "{" + str(kept.index(m[0])) + "}"

    return pattern.sub(swap, english), kept


def unmask(thai: str, kept: list[str]) -> str | None:
    """Put the names back. None if a placeholder is missing or unknown."""
    found = {int(i) for i in _PLACEHOLDER.findall(thai)}
    if found != set(range(len(kept))):
        return None

    def back(m: re.Match) -> str:
        name = kept[int(m[1])]
        before = thai[m.start() - 1] if m.start() else ""
        after = thai[m.end()] if m.end() < len(thai) else ""
        # a space between Thai and Latin letters keeps the word check happy
        return (" " if _THAI_CHAR.match(before) else "") + name + (" " if _THAI_CHAR.match(after) else "")

    return re.sub(r"[ \t]{2,}", " ", _PLACEHOLDER.sub(back, thai)).strip()


def drift_reasons(english: str, thai: str, terms: list[str]) -> list[str]:
    """Why a Thai sentence does not say what the English says ([] = looks faithful)."""
    reasons = []
    for t in terms:
        if not _kept(thai, t):
            reasons.append(f"name missing: {t}")
    # coins the English does not contain ("Coinbase staking" -> "... บิตคอยน์ ...")
    plain_thai = thai
    for compound in _COMPOUNDS:
        plain_thai = plain_thai.replace(compound, "")
    for name in _COIN_NAMES:
        aliases = THAI_ALIASES[name]
        if any(a in plain_thai for a in aliases) and not any(
            _has(english, n) for n, al in THAI_ALIASES.items() if set(al) & set(aliases)
        ):
            reasons.append(f"added name: {aliases[0]}")
    if _THAI_TRADE.search(thai) and not _EN_TRADE.search(english):
        reasons.append("added buy/sell wording")
    if _EN_USD.search(english) and not _TH_USD.search(thai):
        reasons.append("lost currency: dollars")
    if _TH_THB.search(thai) and not _EN_THB.search(english):
        reasons.append("changed currency: baht")
    for en, th, label in MEANING:
        if en.search(english) and not th.search(thai):
            reasons.append(f"lost meaning: {label}")
    ratio = len(thai) / max(len(english), 1)
    if not MIN_RATIO <= ratio <= MAX_RATIO:
        reasons.append(f"length ratio {ratio:.2f}")
    return sorted(set(reasons), key=reasons.index)


def translate_guarded(
    english: str,
    names: list[str],
    translate: Callable[[str], str | None],
    masked_first: bool = False,
) -> tuple[str | None, dict]:
    """-> (Thai or None, info {"pass": "plain"|"masked"|None, "rejected": [reasons...]}).

    masked_first=True skips the plain pass (for short name-heavy graph facts)."""
    terms = protected_terms(english, names)
    info: dict = {"pass": None, "rejected": []}
    passes = ["masked"] if masked_first and terms else ["plain", "masked"] if terms else ["plain"]
    for kind in passes:
        if kind == "plain":
            thai = translate(english)
        else:
            masked, kept = mask(english, terms)
            raw = translate(masked)
            thai = unmask(raw, kept) if raw else None
            if raw and thai is None:
                info["rejected"].append("masked: placeholder lost")
                continue
        if not thai:
            info["rejected"].append(f"{kind}: no translation")
            continue
        problems = drift_reasons(english, thai, terms)
        if not problems:
            info["pass"] = kind
            return thai, info
        info["rejected"].append(f"{kind}: " + "; ".join(problems))
    return None, info
