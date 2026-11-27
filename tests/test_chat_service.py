import json
from pathlib import Path

from agentbase.config import load_agent
from agentbase.providers import MockProvider

from pbutler.chat_service import ChatService
from conftest import tc, PROJECT

YAML = PROJECT / "agents" / "pregnancy.yaml"


def _service(tmp_path, script):
    provider = MockProvider(script)
    svc = ChatService(load_agent(YAML), tmp_path / "pbutler.db", provider=provider,
                      data_dir=tmp_path / "agentdata")
    return svc, provider


def test_red_flag_bypasses_model(conn, profile, tmp_path):
    class ExplodingProvider:
        def chat(self, *a, **k):
            raise AssertionError("model must not be called on red flags")
    svc = ChatService(load_agent(YAML), tmp_path / "pbutler.db",
                      provider=ExplodingProvider(), data_dir=tmp_path / "agentdata")
    out = svc.chat("u1", "我出血了而且腹痛")
    assert out["red_flag"] and out["rule_id"] == "rf_bleeding_pain"
    assert "立即" in out["reply"] and out["steps"] == 0


def test_profile_summary_injected(conn, profile, tmp_path):
    svc, provider = _service(tmp_path, [{"role": "assistant", "content": "好的。"}])
    svc.chat("u1", "我最近需要注意什么")
    system = provider.calls[0]["messages"][0]["content"]
    assert "孕 26 周" in system and "GDM" in system
    assert "{profile_summary}" not in system


def test_tool_flow_and_post_filter(conn, profile, tmp_path):
    svc, provider = _service(tmp_path, [
        tc("search_guideline", {"query": "糖耐 OGTT"}),
        {"role": "assistant", "content": "糖耐在孕 24 至 28 周做，你肯定没事。"},
    ])
    out = svc.chat("u1", "糖耐什么时候做")
    assert out["steps"] == 2 and not out["red_flag"]
    assert "guarantee" in out["violations"] and "肯定没事" not in out["reply"]
    offered = [t["function"]["name"] for t in provider.calls[0]["tools"]]
    assert "triage_check" in offered and "write_file" not in offered


def test_session_continuity(conn, profile, tmp_path):
    svc, provider = _service(tmp_path, [
        {"role": "assistant", "content": "第一答。"},
        {"role": "assistant", "content": "第二答。"},
    ])
    r1 = svc.chat("u1", "问题一")
    r2 = svc.chat("u1", "问题二")
    assert r1["session_id"] == r2["session_id"] == "u-u1"
    history = svc.store.load_history("u-u1")
    assert len(history) == 4
