"""Business tools for the pregnancy butler agent (@tool, auto JSON schema).

All numeric judgement is delegated to deterministic code (reference / safety).
Tools only read or write the structured profile; they never diagnose.
"""
from __future__ import annotations

import json
import os

from agentbase.tools import tool

from pbutler import db, guidelines, safety
from pbutler.reference import gest_age


def _conn():
    return db.connect(os.environ.get("PBUTLER_DB", "data/pbutler.db"))


@tool
def get_profile(user_id: str) -> str:
    """读取当前孕妇档案：孕周、预产期、合并症、订阅状态。只读。"""
    conn = _conn()
    p = db.get_profile(conn, user_id)
    if p is None:
        return json.dumps({"error": "未建档"}, ensure_ascii=False)
    week, day = gest_age(p["due_date"])
    p["gest_week"], p["gest_day"] = week, day
    return json.dumps(p, ensure_ascii=False)


@tool
def query_measurements(user_id: str, code: str = "", limit: int = 10) -> str:
    """查询已入档的产检指标（如 HGB、TSH、SBP、GLU_FAST）。code 为空返回最近全部。"""
    conn = _conn()
    rows = db.query_measurements(conn, user_id, code, limit)
    return json.dumps(rows, ensure_ascii=False)


@tool
def measurement_trend(user_id: str, code: str) -> str:
    """计算某项指标跨孕周的趋势（升/降/平稳），数值计算在代码内完成。"""
    conn = _conn()
    rows = db.query_measurements(conn, user_id, code, limit=50)
    rows = sorted(rows, key=lambda r: (r["week"], r["id"]))
    points = [{"week": r["week"], "value": r["value"], "status": r["status"]} for r in rows]
    direction = "insufficient_data"
    if len(points) >= 2:
        delta = points[-1]["value"] - points[0]["value"]
        span = abs(points[0]["value"]) or 1.0
        direction = "rising" if delta / span > 0.05 else "falling" if delta / span < -0.05 else "stable"
    return json.dumps({"code": code, "points": points, "direction": direction},
                      ensure_ascii=False)


@tool
def search_guideline(query: str) -> str:
    """检索权威指南片段（RAG）。返回带出处与版本的结构化结果；医学结论必须引用来源。"""
    hits = guidelines.search(query)
    if not hits:
        return json.dumps({"hits": [], "note": "未检索到依据，请明确告知用户并建议咨询医生"},
                          ensure_ascii=False)
    return json.dumps({"hits": hits}, ensure_ascii=False)


@tool
def create_reminder(user_id: str, title: str, due_date: str, kind: str = "custom") -> str:
    """为当前孕妇创建一条待办提醒（due_date 格式 YYYY-MM-DD），由调度器执行触达。"""
    conn = _conn()
    task_id = db.add_task(conn, user_id, kind, title, due_date, trigger_type="agent")
    return json.dumps({"task_id": task_id, "title": title, "due_date": due_date},
                      ensure_ascii=False)


@tool
def triage_check(user_id: str, symptoms: str) -> str:
    """症状分诊：规则引擎返回分级与固定建议。level=3 表示立即就医。模型只转述，不得改写。"""
    conn = _conn()
    hit = safety.precheck(symptoms)
    if hit:
        db.log_triage(conn, user_id, symptoms, hit["rule_id"], hit["level"],
                      hit["script_version"])
        return json.dumps({"level": 3, "rule_id": hit["rule_id"], "advice": hit["reply"],
                           "note": "固定话术，必须原样转述"}, ensure_ascii=False)
    return json.dumps({"level": 0,
                       "advice": "未命中红旗清单。建议结合孕周尽快咨询产检医生；若症状加重或出现出血、腹痛、胎动减少、剧烈头痛、视物模糊，立即就医。",
                       "note": "本工具不做诊断"}, ensure_ascii=False)
