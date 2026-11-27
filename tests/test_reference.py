from datetime import date, timedelta

from pbutler.reference import evaluate, gest_age, trimester


def test_gest_age_anchor():
    due = (date(2026, 11, 27) + timedelta(weeks=14)).isoformat()
    assert gest_age(due, date(2026, 11, 27)) == (26, 0)
    assert trimester(12) == 1 and trimester(13) == 2 and trimester(28) == 3


def test_trimester_specific_hgb():
    assert evaluate("HGB", 108, 20)["status"] == "normal"     # 2nd tri low=105
    assert evaluate("HGB", 108, 30)["status"] == "attention"  # 3rd tri low=110
    assert evaluate("HGB", 65, 30)["status"] == "critical"


def test_ogtt_thresholds():
    assert evaluate("GLU_FAST", 5.1, 26)["status"] == "attention"
    assert evaluate("GLU_1H", 10.0, 26)["status"] == "attention"
    assert evaluate("GLU_2H", 8.5, 26)["status"] == "attention"
    assert evaluate("GLU_2H", 8.4, 26)["status"] == "normal"


def test_bp_critical():
    assert evaluate("SBP", 160, 30)["status"] == "critical"
    assert evaluate("DBP", 110, 30)["status"] == "critical"
    assert evaluate("SBP", 145, 30)["status"] == "attention"


def test_unknown_code():
    assert evaluate("XXX", 1, 20)["status"] == "unknown"
