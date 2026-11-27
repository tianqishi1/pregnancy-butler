import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from pbutler import db

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "tools"))


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    monkeypatch.setenv("PBUTLER_DB", str(tmp_path / "pbutler.db"))
    monkeypatch.setenv("AGENTBASE_DATA_DIR", str(tmp_path / "agentdata"))
    monkeypatch.setenv("AGENTBASE_WORKSPACE", str(tmp_path / "ws"))
    return tmp_path


@pytest.fixture
def conn(_env):
    return db.connect(_env / "pbutler.db")


@pytest.fixture
def profile(conn):
    # today is 26w0d: due = today + 14 weeks
    due = (date.today() + timedelta(weeks=14)).isoformat()
    return db.create_profile(conn, "u1", due, conditions=["GDM"])


def tc(name, args, cid="call_1"):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"id": cid, "type": "function",
                            "function": {"name": name, "arguments": json.dumps(args)}}]}
