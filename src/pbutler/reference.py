"""Gestational age math and trimester-specific reference ranges.

DRAFT CONTENT: ranges below are placeholders for the MVP skeleton and MUST be
signed off by the obstetric advisor before any production use.
All numeric judgement happens here in deterministic code, never in the model.
"""
from __future__ import annotations

from datetime import date

DRAFT_NOTICE = "参考范围为草案，上线前须产科顾问签署"

# code -> unit + trimester ranges (low, high) + critical thresholds
RANGES: dict[str, dict] = {
    "HGB": {"unit": "g/L", "ranges": {1: (110, 150), 2: (105, 150), 3: (110, 150)},
            "critical_low": 70, "name": "血红蛋白"},
    "TSH": {"unit": "mIU/L", "ranges": {1: (0.1, 2.5), 2: (0.2, 3.0), 3: (0.3, 3.0)},
            "name": "促甲状腺激素"},
    "SBP": {"unit": "mmHg", "ranges": {1: (90, 139), 2: (90, 139), 3: (90, 139)},
            "critical_high": 160, "name": "收缩压"},
    "DBP": {"unit": "mmHg", "ranges": {1: (60, 89), 2: (60, 89), 3: (60, 89)},
            "critical_high": 110, "name": "舒张压"},
    "GLU_FAST": {"unit": "mmol/L", "ranges": {1: (3.3, 5.1), 2: (3.3, 5.1), 3: (3.3, 5.1)}, "inclusive_high": True,
                 "name": "糖耐空腹血糖"},
    "GLU_1H": {"unit": "mmol/L", "ranges": {1: (0, 10.0), 2: (0, 10.0), 3: (0, 10.0)}, "inclusive_high": True,
               "name": "糖耐1小时血糖"},
    "GLU_2H": {"unit": "mmol/L", "ranges": {1: (0, 8.5), 2: (0, 8.5), 3: (0, 8.5)}, "inclusive_high": True,
               "name": "糖耐2小时血糖"},
    "WBC": {"unit": "10^9/L", "ranges": {1: (4, 15), 2: (4, 15), 3: (4, 15)},
            "name": "白细胞"},
}


def gest_age(due_date: str, on_date: date | None = None) -> tuple[int, int]:
    """Return (week, day) of gestational age anchored on the due date (40w)."""
    on = on_date or date.today()
    due = date.fromisoformat(due_date)
    days = 280 - (due - on).days
    days = max(0, min(days, 300))
    return days // 7, days % 7


def trimester(week: int) -> int:
    if week < 13:
        return 1
    if week < 28:
        return 2
    return 3


def evaluate(code: str, value: float, week: int) -> dict:
    """Deterministic range check. status: normal / attention / critical / unknown."""
    spec = RANGES.get(code)
    if spec is None:
        return {"code": code, "status": "unknown", "note": "无参考范围，需医生判断"}
    tri = trimester(week)
    low, high = spec["ranges"][tri]
    status = "normal"
    note = ""
    if "critical_high" in spec and value >= spec["critical_high"]:
        status, note = "critical", "达到危急值，请立即联系医生或就医"
    elif "critical_low" in spec and value <= spec["critical_low"]:
        status, note = "critical", "达到危急值，请立即联系医生或就医"
    elif value < low or value > high or (spec.get("inclusive_high") and value >= high):
        status, note = "attention", "超出孕期参考范围，建议尽快门诊复查"
    return {"code": code, "name": spec["name"], "value": value, "unit": spec["unit"],
            "week": week, "trimester": tri, "ref_low": low, "ref_high": high,
            "status": status, "note": note, "draft": DRAFT_NOTICE}
