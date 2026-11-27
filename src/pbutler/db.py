"""SQLite storage: the structured profile is the single source of truth.

Schema follows the design doc (7 tables). Designed to migrate to PostgreSQL
later; only this connection layer changes.
"""
from __future__ import annotations

import json
import os
import sqlite3
from datetime import date, timedelta
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS profile (
  user_id TEXT PRIMARY KEY,
  due_date TEXT NOT NULL,
  lmp TEXT,
  conditions TEXT NOT NULL DEFAULT '[]',
  subscription TEXT NOT NULL DEFAULT 'free',
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS report (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id TEXT NOT NULL,
  type TEXT NOT NULL,
  exam_date TEXT NOT NULL,
  image_path TEXT,
  status TEXT NOT NULL DEFAULT 'processed',
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS measurement (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  report_id INTEGER,
  user_id TEXT NOT NULL,
  code TEXT NOT NULL,
  value REAL NOT NULL,
  unit TEXT NOT NULL,
  week INTEGER NOT NULL,
  ref_low REAL,
  ref_high REAL,
  status TEXT NOT NULL,
  confidence TEXT NOT NULL DEFAULT 'high',
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS event (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  content TEXT NOT NULL,
  source_session TEXT,
  confirmed INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS task (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id TEXT NOT NULL,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  due_date TEXT NOT NULL,
  trigger_type TEXT NOT NULL DEFAULT 'time',
  status TEXT NOT NULL DEFAULT 'open',
  notified_at TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS triage_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id TEXT,
  input_summary TEXT NOT NULL,
  rule_id TEXT NOT NULL,
  level INTEGER NOT NULL,
  script_version TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS share (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_id TEXT NOT NULL,
  member TEXT NOT NULL,
  permission TEXT NOT NULL DEFAULT 'read_summary'
);
"""


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = Path(db_path or os.environ.get("PBUTLER_DB", "data/pbutler.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def create_profile(conn, user_id: str, due_date: str, lmp: str = "",
                   conditions: list[str] | None = None) -> dict:
    conn.execute(
        "INSERT OR REPLACE INTO profile (user_id, due_date, lmp, conditions) VALUES (?,?,?,?)",
        (user_id, due_date, lmp, json.dumps(conditions or [], ensure_ascii=False)))
    conn.commit()
    return get_profile(conn, user_id)


def get_profile(conn, user_id: str) -> dict | None:
    row = conn.execute("SELECT * FROM profile WHERE user_id=?", (user_id,)).fetchone()
    if row is None:
        return None
    d = dict(row)
    d["conditions"] = json.loads(d["conditions"])
    return d


def add_report(conn, user_id: str, report_type: str, exam_date: str,
               image_path: str = "") -> int:
    cur = conn.execute(
        "INSERT INTO report (user_id, type, exam_date, image_path) VALUES (?,?,?,?)",
        (user_id, report_type, exam_date, image_path))
    conn.commit()
    return cur.lastrowid


def add_measurement(conn, report_id: int | None, user_id: str, code: str, value: float,
                    unit: str, week: int, ref_low, ref_high, status: str,
                    confidence: str = "high") -> int:
    cur = conn.execute(
        "INSERT INTO measurement (report_id, user_id, code, value, unit, week, ref_low,"
        " ref_high, status, confidence) VALUES (?,?,?,?,?,?,?,?,?,?)",
        (report_id, user_id, code, value, unit, week, ref_low, ref_high, status, confidence))
    conn.commit()
    return cur.lastrowid


def query_measurements(conn, user_id: str, code: str = "", limit: int = 10) -> list[dict]:
    if code:
        rows = conn.execute(
            "SELECT * FROM measurement WHERE user_id=? AND code=? ORDER BY week DESC, id DESC LIMIT ?",
            (user_id, code, limit)).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM measurement WHERE user_id=? ORDER BY week DESC, id DESC LIMIT ?",
            (user_id, limit)).fetchall()
    return [dict(r) for r in rows]


def add_task(conn, user_id: str, kind: str, title: str, due_date: str,
             trigger_type: str = "time") -> int:
    exists = conn.execute(
        "SELECT id FROM task WHERE user_id=? AND title=? AND status='open'",
        (user_id, title)).fetchone()
    if exists:
        return exists["id"]
    cur = conn.execute(
        "INSERT INTO task (user_id, kind, title, due_date, trigger_type) VALUES (?,?,?,?,?)",
        (user_id, kind, title, due_date, trigger_type))
    conn.commit()
    return cur.lastrowid


def open_tasks(conn, user_id: str = "") -> list[dict]:
    if user_id:
        rows = conn.execute("SELECT * FROM task WHERE user_id=? AND status='open' ORDER BY due_date",
                            (user_id,)).fetchall()
    else:
        rows = conn.execute("SELECT * FROM task WHERE status='open' ORDER BY due_date").fetchall()
    return [dict(r) for r in rows]


def log_triage(conn, user_id: str, input_summary: str, rule_id: str, level: int,
               script_version: str) -> None:
    conn.execute(
        "INSERT INTO triage_log (user_id, input_summary, rule_id, level, script_version)"
        " VALUES (?,?,?,?,?)", (user_id, input_summary[:500], rule_id, level, script_version))
    conn.commit()
