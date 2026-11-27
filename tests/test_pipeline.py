from datetime import date, timedelta

from pbutler import db
from pbutler.report_pipeline import MockExtractor, process_report, interpretation_message


def test_ogtt_pipeline_creates_retest_task(conn, profile):
    exam = date.today().isoformat()
    result = process_report(conn, "u1", "ogtt", exam, "", MockExtractor())
    assert result["week"] == 26
    assert "GLU_2H" in result["abnormal"]          # 8.9 > 8.5
    assert "GLU_FAST" not in result["abnormal"]    # 4.8 normal
    tasks = db.open_tasks(conn, "u1")
    assert any(t["trigger_type"] == "state" and "GLU_2H" in t["title"] for t in tasks)
    retest = [t for t in tasks if "GLU_2H" in t["title"]][0]
    assert retest["due_date"] == (date.today() + timedelta(days=2)).isoformat()


def test_low_confidence_needs_confirmation(conn, profile):
    ext = MockExtractor({"cbc": {"HGB": {"value": 108, "unit": "g/L", "confidence": "low"}}})
    result = process_report(conn, "u1", "cbc", date.today().isoformat(), "", ext)
    assert result["needs_confirmation"] and result["abnormal"] == []
    rows = db.query_measurements(conn, "u1", "HGB")
    assert rows[0]["status"] == "needs_confirmation"


def test_critical_bp_creates_urgent_task(conn, profile):
    ext = MockExtractor({"bp": {"SBP": {"value": 165, "unit": "mmHg", "confidence": "high"},
                                "DBP": {"value": 95, "unit": "mmHg", "confidence": "high"}}})
    result = process_report(conn, "u1", "bp", date.today().isoformat(), "", ext)
    tasks = db.open_tasks(conn, "u1")
    assert any(t["kind"] == "urgent_review" for t in tasks)


def test_unit_normalization_and_missing_profile(conn, profile):
    ext = MockExtractor({"thyroid": {"TSH": {"value": 2.1, "unit": "miu/l", "confidence": "high"}}})
    process_report(conn, "u1", "thyroid", date.today().isoformat(), "", ext)
    assert db.query_measurements(conn, "u1", "TSH")[0]["unit"] == "mIU/L"
    try:
        process_report(conn, "nobody", "cbc", date.today().isoformat(), "", MockExtractor())
        assert False
    except ValueError:
        pass


def test_interpretation_message_is_structured(conn, profile):
    result = process_report(conn, "u1", "ogtt", date.today().isoformat(), "", MockExtractor())
    msg = interpretation_message(result)
    assert "系统事件" in msg and "GLU_2H" in msg
