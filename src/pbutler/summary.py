"""Profile summary rendering: <= ~800 tokens injected into system_prompt.

The structured profile is the single source of truth; we never replay chat
history for medical facts.
"""
from __future__ import annotations

from datetime import date

from . import db
from .reference import gest_age


def render(conn, user_id: str, today: date | None = None) -> str:
    profile = db.get_profile(conn, user_id)
    if profile is None:
        return "（用户尚未建档，请先引导用户提供预产期或末次月经完成建档）"
    week, day = gest_age(profile["due_date"], today)
    parts = [f"当前孕 {week} 周+{day} 天，预产期 {profile['due_date']}。"]
    if profile["conditions"]:
        parts.append("合并症标签：" + "、".join(profile["conditions"]) + "。")
    abnormal = [m for m in db.query_measurements(conn, user_id, limit=30)
                if m["status"] in ("attention", "critical")][:5]
    if abnormal:
        items = [f"{m['code']} {m['value']}{m['unit']}（孕{m['week']}周，{m['status']}）"
                 for m in abnormal]
        parts.append("近期异常指标：" + "；".join(items) + "。")
    else:
        parts.append("近期无已入档的异常指标。")
    tasks = db.open_tasks(conn, user_id)[:5]
    if tasks:
        parts.append("未完成待办：" + "；".join(f"{t['title']}（{t['due_date']}）" for t in tasks) + "。")
    text = "".join(parts)
    return text[:600]
