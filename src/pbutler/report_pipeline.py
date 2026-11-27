"""Report understanding pipeline: independent async-style worker, NOT AgentLoop.

The base provider is text-only today, and extraction is a one-shot structured
task, so the worker calls the VL model directly (OpenAI-compatible endpoint).
Steps: preprocess -> extract -> validate & range-check -> store -> event.
Interpretation is generated afterwards by the chat agent from stored data.
"""
from __future__ import annotations

import base64
import json
import os
from datetime import date, timedelta
from pathlib import Path

from . import db
from .reference import evaluate, gest_age

FIELD_TEMPLATES: dict[str, list[str]] = {
    "ogtt": ["GLU_FAST", "GLU_1H", "GLU_2H"],
    "cbc": ["HGB", "WBC"],
    "bp": ["SBP", "DBP"],
    "thyroid": ["TSH"],
}

_UNIT_ALIASES = {"mmol/l": "mmol/L", "g/l": "g/L", "miu/l": "mIU/L",
                 "mmhg": "mmHg", "10^9/l": "10^9/L"}


def _norm_unit(unit: str) -> str:
    return _UNIT_ALIASES.get(unit.strip().lower(), unit.strip())


class MockExtractor:
    """Canned extraction for offline tests / demo. No API key needed."""

    def __init__(self, results: dict[str, dict] | None = None):
        self.results = results or {
            "ogtt": {"GLU_FAST": {"value": 4.8, "unit": "mmol/L", "confidence": "high"},
                     "GLU_1H": {"value": 9.2, "unit": "mmol/L", "confidence": "high"},
                     "GLU_2H": {"value": 8.9, "unit": "mmol/L", "confidence": "high"}},
            "cbc": {"HGB": {"value": 108, "unit": "g/L", "confidence": "high"},
                    "WBC": {"value": 9.5, "unit": "10^9/L", "confidence": "high"}},
            "bp": {"SBP": {"value": 128, "unit": "mmHg", "confidence": "high"},
                   "DBP": {"value": 82, "unit": "mmHg", "confidence": "high"}},
            "thyroid": {"TSH": {"value": 2.1, "unit": "mIU/L", "confidence": "high"}},
        }

    def extract(self, image_path: str, report_type: str) -> dict:
        return self.results.get(report_type, {})


class VLExtractor:
    """Direct qwen-vl call via DashScope OpenAI-compatible mode (production path)."""

    def __init__(self, model: str = "qwen-vl-max", base_url: str | None = None,
                 api_key_env: str = "DASHSCOPE_API_KEY"):
        self.model = model
        self.base_url = base_url or os.environ.get(
            "DASHSCOPE_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
        self.api_key_env = api_key_env

    def extract(self, image_path: str, report_type: str) -> dict:
        from openai import OpenAI
        client = OpenAI(base_url=self.base_url, api_key=os.environ[self.api_key_env])
        b64 = base64.b64encode(Path(image_path).read_bytes()).decode()
        fields = ", ".join(FIELD_TEMPLATES.get(report_type, []))
        prompt = (
            f"这是一份孕期检查报告（类型 {report_type}）。请只抽取以下字段：{fields}。"
            '输出 JSON：{"字段名": {"value": 数值, "unit": "单位", "confidence": "high|low"}}。'
            "读不清的字段 confidence 填 low，不要猜测。只输出 JSON。")
        resp = client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                {"type": "text", "text": prompt}]}],
            temperature=0.0)
        text = resp.choices[0].message.content.strip()
        if text.startswith("```"):
            text = text.strip("`")
            text = text[4:] if text.lower().startswith("json") else text
        return json.loads(text)


def process_report(conn, user_id: str, report_type: str, exam_date: str,
                   image_path: str, extractor) -> dict:
    """Extract -> validate -> gest-week range check -> store -> follow-up tasks."""
    profile = db.get_profile(conn, user_id)
    if profile is None:
        raise ValueError(f"user '{user_id}' has no profile")
    if report_type not in FIELD_TEMPLATES:
        raise ValueError(f"unsupported report type '{report_type}'")
    week, _ = gest_age(profile["due_date"], date.fromisoformat(exam_date))
    raw = extractor.extract(image_path, report_type)
    report_id = db.add_report(conn, user_id, report_type, exam_date, image_path)
    measurements, abnormal, needs_confirmation, tasks = [], [], [], []
    for code in FIELD_TEMPLATES[report_type]:
        item = raw.get(code)
        if not item:
            needs_confirmation.append({"code": code, "reason": "missing"})
            continue
        try:
            value = float(item["value"])
        except (TypeError, ValueError):
            needs_confirmation.append({"code": code, "reason": "unparseable"})
            continue
        unit = _norm_unit(str(item.get("unit", "")))
        confidence = item.get("confidence", "high")
        result = evaluate(code, value, week)
        status = result["status"]
        if confidence == "low":
            status = "needs_confirmation"
            needs_confirmation.append({"code": code, "reason": "low_confidence"})
        db.add_measurement(conn, report_id, user_id, code, value, unit, week,
                           result.get("ref_low"), result.get("ref_high"), status, confidence)
        measurements.append({"code": code, "value": value, "unit": unit, "status": status})
        if status in ("attention", "critical"):
            abnormal.append(code)
            if status == "critical":
                tid = db.add_task(conn, user_id, "urgent_review",
                                  f"{code} 达到危急值，请立即就医", exam_date, "state")
            else:
                retest = (date.fromisoformat(exam_date) + timedelta(days=2)).isoformat()
                tid = db.add_task(conn, user_id, "retest",
                                  f"{code} 异常，建议复查并咨询医生", retest, "state")
            tasks.append(tid)
    return {"report_id": report_id, "report_type": report_type, "week": week,
            "measurements": measurements, "abnormal": abnormal,
            "needs_confirmation": needs_confirmation, "tasks_created": tasks}


def interpretation_message(result: dict) -> str:
    """System event fed to the chat agent after a report is stored."""
    return ("[系统事件] 新产检报告已入档，请基于档案数据向用户解读。"
            f"报告类型 {result['report_type']}，孕 {result['week']} 周，"
            f"结构化结果：{json.dumps(result['measurements'], ensure_ascii=False)}。"
            "只解释已校验的结构化数据，异常项给出复查与就医引导，不做诊断。")
