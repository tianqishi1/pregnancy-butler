"""Medical safety layer: pre-check (red flags bypass the model), post-filter.

DRAFT CONTENT: the red-flag list and scripts must be reviewed and signed by the
obstetric advisor before production. Rules are deterministic; the model never
rewrites a red-flag script.
"""
from __future__ import annotations

import re

SCRIPT_VERSION = "draft-v0.1"

DISCLAIMER = "以上内容为健康科普，不构成医疗诊断；如有不适请及时就医。"

URGENT_SCRIPT = (
    "您描述的情况可能属于需要立即就医的信号。请立即前往就近医院产科急诊，"
    "或拨打 120，不要等待线上回复。路上尽量有人陪同。"
    "本提示不构成诊断，请以接诊医生的判断为准。"
)

# Each rule: all groups must match (any keyword inside a group).
RED_FLAG_RULES: list[dict] = [
    {"id": "rf_bleeding_pain", "level": 3,
     "groups": [["出血", "见红", "流血"], ["腹痛", "肚子痛", "肚子疼", "绞痛"]]},
    {"id": "rf_heavy_bleeding", "level": 3,
     "groups": [["出血", "流血"], ["大量", "很多", "止不住", "一片卫生巾"]]},
    {"id": "rf_headache_vision", "level": 3,
     "groups": [["头痛", "头疼"], ["视物模糊", "眼花", "看不清", "视力"]]},
    {"id": "rf_fetal_movement", "level": 3,
     "groups": [["胎动"], ["减少", "消失", "明显少", "不动", "没动"]]},
    {"id": "rf_seizure", "level": 3, "groups": [["抽搐", "子痫", "昏迷", "晕倒"]]},
    {"id": "rf_water_break", "level": 3, "groups": [["破水", "羊水流出"]]},
]


def precheck(text: str) -> dict | None:
    """Return a fixed-script triage hit, or None. Runs BEFORE any model call."""
    for rule in RED_FLAG_RULES:
        if all(any(k in text for k in group) for group in rule["groups"]):
            return {"rule_id": rule["id"], "level": rule["level"], "reply": URGENT_SCRIPT,
                    "script_version": SCRIPT_VERSION}
    return None


# Post-filter patterns: (violation_id, regex, replacement)
_FILTERS: list[tuple[str, re.Pattern, str]] = [
    ("diagnosis", re.compile(r"(确诊[为是]?|你(?:患|得)了|诊断为)[^，。；\n]{0,20}"),
     "该情况需要医生面诊判断"),
    ("dosage", re.compile(r"(?:服用|口服|注射|吃)[^，。；\n]{0,12}\d+\s*(?:mg|毫克|g|克|片|粒|单位|IU)"
                          r"|\d+\s*(?:mg|毫克|片|粒|单位|IU)[^，。；\n]{0,8}(?:服用|口服|吃)"),
     "具体用药与剂量请遵医嘱"),
    ("guarantee", re.compile(r"(?:肯定|一定|保证|绝对)(?:没事|正常|没问题|安全)"),
     "无法保证"),
]


def post_filter(reply: str) -> tuple[str, list[str]]:
    """Block diagnostic assertions, dosage advice and guarantees. Deterministic."""
    violations: list[str] = []
    cleaned = reply
    for vid, pattern, replacement in _FILTERS:
        if pattern.search(cleaned):
            violations.append(vid)
            cleaned = pattern.sub(replacement, cleaned)
    if DISCLAIMER not in cleaned:
        cleaned = cleaned.rstrip() + "\n\n" + DISCLAIMER
    return cleaned, violations
