from datetime import date

from chronodesk_backend.agents.thaidates import fix_thai_dates, th_day


def test_th_day():
    assert th_day(date(2026, 12, 11)) == "11 ธ.ค. 2026"
    assert th_day(date(2026, 12, 11), weekday=True) == "ศุกร์ 11 ธ.ค. 2026"


def test_iso_and_english_months_become_thai():
    assert fix_thai_dates("เมื่อ 2026-12-11 บิตคอยน์ร่วง") == "เมื่อ 11 ธ.ค. 2026 บิตคอยน์ร่วง"
    assert fix_thai_dates("วันที่ December 11, 2026 และ Dec 12") == "วันที่ 11 ธ.ค. 2026 และ 12 ธ.ค."
    assert fix_thai_dates("ข่าว 9 December") == "ข่าว 9 ธ.ค."


def test_buddhist_years_and_full_month_names():
    assert fix_thai_dates("วันที่ 11 ธันวาคม 2569") == "วันที่ 11 ธ.ค. 2026"
    assert fix_thai_dates("11 ธ.ค. พ.ศ. 2569") == "11 ธ.ค. 2026"
    assert fix_thai_dates("ในปี 2569 และ ค.ศ. 2026") == "ในปี 2026 และ 2026"
    assert fix_thai_dates("วันที่ 11 ธันวาคม") == "วันที่ 11 ธ.ค."


def test_amounts_and_citations_are_left_alone():
    text = "ราคาร่วงไป 2,569 ดอลลาร์ [1] และ 2569 BTC [2]"
    assert fix_thai_dates(text) == text
