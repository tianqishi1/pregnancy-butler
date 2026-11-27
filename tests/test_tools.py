import json

from agentbase.tools import registry
import pregnancy_tools  # noqa: F401  (registers tools; path added via conftest env)


def test_tools_registered_with_schema():
    for name in ["get_profile", "query_measurements", "measurement_trend",
                 "search_guideline", "create_reminder", "triage_check"]:
        t = registry.get(name)
        assert t is not None, name
        assert t.schema()["function"]["parameters"]["type"] == "object"


def test_profile_and_reminder_tools(conn, profile):
    out = json.loads(registry.call("get_profile", {"user_id": "u1"}))
    assert out["gest_week"] == 26 and out["conditions"] == ["GDM"]
    out = json.loads(registry.call("create_reminder",
                                   {"user_id": "u1", "title": "复查血糖", "due_date": "2026-12-01"}))
    assert out["task_id"] > 0


def test_triage_tool_fixed_script(conn, profile):
    out = json.loads(registry.call("triage_check",
                                   {"user_id": "u1", "symptoms": "出血伴腹痛"}))
    assert out["level"] == 3 and out["rule_id"] == "rf_bleeding_pain"
    rows = conn.execute("SELECT * FROM triage_log").fetchall()
    assert len(rows) == 1


def test_guideline_tool_returns_sources():
    out = json.loads(registry.call("search_guideline", {"query": "糖耐 OGTT 血糖"}))
    assert out["hits"] and out["hits"][0]["source"] and out["hits"][0]["version"]
    empty = json.loads(registry.call("search_guideline", {"query": "zzzz"}))
    assert empty["hits"] == []
