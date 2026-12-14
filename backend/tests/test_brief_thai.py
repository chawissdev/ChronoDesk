"""Brief Thai guard: protected names, placeholders and the drift check (no LLM)."""

from chronodesk_backend.brief.thai import drift_reasons, mask, protected_terms, translate_guarded, unmask

COINBASE = "A Washington judge ruled that Coinbase staking is not a security, ending a 3.5-year legal battle."


def test_protected_terms_from_graph_names_tickers_and_terms():
    terms = protected_terms("Goldman Sachs dropped its Bitcoin ETF while USDT and Ledger made news.", ["Goldman Sachs", "Goldman", "Ledger"])
    assert terms[0] == "Goldman Sachs"
    assert {"Ledger", "ETF", "USDT"} <= set(terms)
    assert "Goldman" not in terms  # inside a longer name


def test_mask_and_unmask_round_trip_with_spacing():
    masked, kept = mask("Ledger disclosed a Taproot flaw; Ledger patched it.", ["Ledger", "Taproot"])
    assert masked == "{0} disclosed a {1} flaw; {0} patched it."
    assert kept == ["Ledger", "Taproot"]
    assert unmask("{0}เปิดเผยช่องโหว่{1}", kept) == "Ledger เปิดเผยช่องโหว่ Taproot"


def test_unmask_rejects_lost_or_invented_placeholders():
    assert unmask("เปิดเผยช่องโหว่ {1}", ["Ledger", "Taproot"]) is None
    assert unmask("{0} {1} {2}", ["Ledger", "Taproot"]) is None


def test_drift_catches_the_coinbase_buy_bitcoin_case():
    thai = "ผู้พิพากษาในวอชิงตันตัดสินว่าการซื้อเหรียญบิตคอยน์เพื่อใช้ในระบบ Staking ของ Coinbase ไม่ถือเป็นหลักทรัพย์ ปิดคดีที่กินเวลานานกว่า 3 ปีครึ่ง"
    reasons = drift_reasons(COINBASE, thai, protected_terms(COINBASE, ["Coinbase"]))
    assert "added buy/sell wording" in reasons
    assert any(r.startswith("added name") for r in reasons)


def test_drift_catches_lost_name_and_flipped_meaning():
    english = "A sanctioned Russian firm named A7 swapped Moscow cash for USDT."
    thai = "บริษัทรัสเซียที่ได้รับอนุญาตแลกเงินสดในมอสโกเป็น USDT"
    reasons = drift_reasons(english, thai, protected_terms(english, ["A7"]))
    assert "name missing: A7" in reasons and "lost meaning: sanctioned" in reasons


def test_thai_spelling_of_a_big_name_is_fine():
    english = "Bitcoin fell below $48,000 as the Fed signalled more hikes."
    thai = "บิตคอยน์ร่วงต่ำกว่า 48,000 ดอลลาร์ ขณะที่เฟดส่งสัญญาณขึ้นดอกเบี้ยอีก"
    assert drift_reasons(english, thai, protected_terms(english, ["Fed"])) == []


def test_length_ratio():
    english = "Nestlé confirmed a data breach where hackers demanded $80 million in Bitcoin and Monero."
    assert any(r.startswith("length ratio") for r in drift_reasons(english, "เนสท์เล่", []))


def test_guarded_falls_back_to_masked_pass_then_restores_names():
    calls = []

    def fake(text: str) -> str:
        calls.append(text)
        if "{0}" in text:  # masked pass: faithful
            return "ผู้พิพากษาในวอชิงตันตัดสินว่า {1} ของ {0} ไม่ถือเป็นหลักทรัพย์ ปิดคดีความที่ยืดเยื้อมานาน 3.5 ปี"
        return "ผู้พิพากษาตัดสินว่าการซื้อเหรียญบิตคอยน์เพื่อ Staking ของ Coinbase ไม่ถือเป็นหลักทรัพย์ ปิดคดีที่นาน 3.5 ปี"

    thai, info = translate_guarded(COINBASE, ["Coinbase"], fake)
    assert info["pass"] == "masked" and len(calls) == 2
    assert "Coinbase" in thai and "staking" in thai and "ซื้อ" not in thai
    assert info["rejected"][0].startswith("plain:")


def test_guarded_gives_up_when_both_passes_drift():
    thai, info = translate_guarded("Ledger fixed a flaw.", ["Ledger"], lambda text: "บัญชีรายชื่อแก้ไขข้อบกพร่องแล้ว")
    assert thai is None and info["pass"] is None and len(info["rejected"]) == 2


def test_facts_use_masked_pass_first():
    seen = []

    def fake(text):
        seen.append(text)
        return "{0} เปิดเผยช่องโหว่ใน {1}"

    thai, info = translate_guarded("Ledger disclosed vulnerability in Taproot", ["Ledger"], fake, masked_first=True)
    assert seen == ["{0} disclosed vulnerability in {1}"]
    assert thai == "Ledger เปิดเผยช่องโหว่ใน Taproot" and info["pass"] == "masked"


def test_currency_drift_is_caught():
    assert "changed currency: baht" in drift_reasons("BTC tested $50K", "BTC ทดสอบที่ 50,000 บาท", ["BTC"])
    assert "lost currency: dollars" in drift_reasons("BTC tested $50K", "BTC ทดสอบที่ 50,000", ["BTC"])
    assert drift_reasons("BTC tested $50K", "BTC ทดสอบระดับ 50,000 ดอลลาร์", ["BTC"]) == []


def test_us_dollars_is_not_an_added_country():
    english = "Kristijan Krstic pleaded guilty to a $62 million fraud."
    thai = "Kristijan Krstic รับสารภาพว่ามีความผิดฐานฉ้อโกงมูลค่า 62 ล้านดอลลาร์สหรัฐ"
    assert drift_reasons(english, thai, ["Kristijan Krstic"]) == []


def test_explaining_names_and_thai_spellings_are_fine():
    english = "The Federal Reserve raised rates as Bitcoin ETFs saw inflows."
    thai = "ธนาคารกลางสหรัฐฯ (เฟด) ขึ้นดอกเบี้ย ขณะที่ Bitcoin ETF มีเงินไหลเข้า"
    assert drift_reasons(english, thai, protected_terms(english, ["Federal Reserve"])) == []


def test_misspelled_coin_is_caught():
    english = "Hackers demanded $80 million in Bitcoin and Monero."
    thai = "แฮกเกอร์เรียกค่าไถ่เป็นบิตคอยน์และเมโรโนมูลค่า 80 ล้านดอลลาร์"
    assert "name missing: Monero" in drift_reasons(english, thai, protected_terms(english, []))
