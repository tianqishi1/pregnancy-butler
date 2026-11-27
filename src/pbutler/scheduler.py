"""Proactive scheduler: gest-week plan templates + time/state/event triggers.

Deterministic tick() scans tasks; personalized copy can call the chat service,
simple reminders use fixed templates to save cost. WeChat delivery is stubbed
as a notification list in the MVP skeleton.
"""
from __future__ import annotations

from datetime import date, timedelta

from . import db
from .reference import gest_age

# Anchored on the due date (40w). due = window end.
PLAN_TEMPLATE: list[dict] = [
    {"kind": "checkup", "title": "NT 超声（11 至 13+6 周）", "week_end": 13},
    {"kind": "checkup", "title": "系统超声大排畸（20 至 24 周）", "week_end": 24},
    {"kind": "checkup", "title": "糖耐 OGTT（24 至 28 周）", "week_end": 28},
    {"kind": "habit", "title": "开始每天数胎动（28 周起）", "week_end": 28},
    {"kind": "checkup", "title": "36 周起每周产检并评估分娩方式", "week_end": 36},
]

WEEKLY_CAP = 3  # max proactive messages per user per week (urgent bypasses)


def generate_plan(conn, user_id: str, today: date | None = None) -> list[int]:
    profile = db.get_profile(conn, user_id)
    if profile is None:
        return []
    due = date.fromisoformat(profile["due_date"])
    week, _ = gest_age(profile["due_date"], today)
    created = []
    for item in PLAN_TEMPLATE:
        if week > item["week_end"]:
            continue  # window already passed
        due_date = (due - timedelta(days=(40 - item["week_end"]) * 7)).isoformat()
        created.append(db.add_task(conn, user_id, item["kind"], item["title"],
                                   due_date, "time"))
    return created


def tick(conn, today: date | None = None, notify_cap: int = WEEKLY_CAP) -> list[dict]:
    """Scan all profiles; emit notifications for tasks due within 3 days."""
    today = today or date.today()
    horizon = (today + timedelta(days=3)).isoformat()
    week_ago = (today - timedelta(days=7)).isoformat()
    notifications = []
    profiles = conn.execute("SELECT user_id FROM profile").fetchall()
    for row in profiles:
        uid = row["user_id"]
        generate_plan(conn, uid, today)
        sent = conn.execute(
            "SELECT COUNT(*) AS n FROM task WHERE user_id=? AND notified_at IS NOT NULL"
            " AND notified_at >= ?", (uid, week_ago)).fetchone()["n"]
        for task in db.open_tasks(conn, uid):
            if task["notified_at"]:
                continue
            if task["due_date"] > horizon:
                continue
            urgent = task["kind"] == "urgent_review"
            if not urgent and sent >= notify_cap:
                continue
            text = (f"【孕期管家提醒】{task['title']}，建议时间 {task['due_date']}。"
                    "请按产检医生安排执行；如有不适及时就医。")
            notifications.append({"user_id": uid, "task_id": task["id"],
                                  "title": task["title"], "due_date": task["due_date"],
                                  "urgent": urgent, "text": text,
                                  "channel": "wechat_subscribe_message"})
            conn.execute("UPDATE task SET notified_at=? WHERE id=?",
                         (today.isoformat(), task["id"]))
            sent += 1
    conn.commit()
    return notifications
