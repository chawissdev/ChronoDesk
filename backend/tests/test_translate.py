from chronodesk_backend.enrich.translate import _clean, check_translation

SOURCE = (
    "Goldman Sachs scraps Bitcoin income ETF as acquisitions change the playbook. "
    "The investment bank withdrew its ETF filing eight days after completing the NEOS acquisition."
)


def test_good_translation_passes():
    thai = (
        "Goldman Sachs ยกเลิกการยื่นขอ Bitcoin income ETF เนื่องจากกลยุทธ์การเข้าซื้อกิจการเปลี่ยนไป "
        "ธนาคารถอนการยื่นขอ ETF แปดวันหลังจากซื้อกิจการ NEOS เสร็จสิ้น"
    )
    assert check_translation(SOURCE, thai) is None


def test_foreign_script_is_rejected():
    # Real failure seen with qwen3.5:9b: a Russian word in the middle of Thai.
    thai = "Goldman Sachs ถอนเอกสารยื่นขอจดทะเบียนกองทุนไป 8 วันหลังจากปิด сделка การซื้อกิจการ NEOS"
    assert check_translation(SOURCE, thai) == "foreign script"


def test_dropped_lines_are_rejected():
    # Real failure seen with Typhoon: only the headline came back.
    assert check_translation(SOURCE, "โกลด์แมนยกเลิก ETF").startswith("too short")


def test_untranslated_text_is_rejected():
    assert check_translation(SOURCE, SOURCE) == "not Thai"


def test_empty_is_rejected():
    assert check_translation(SOURCE, "  ") == "empty"


def test_label_prefix_is_removed():
    assert _clean("คำแปล:  ข่าว   บิตคอยน์") == "ข่าว บิตคอยน์"
