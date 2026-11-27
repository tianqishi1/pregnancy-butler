from datetime import date, timedelta

from fastapi.testclient import TestClient
from agentbase.providers import MockProvider

from pbutler.api import create_app
from conftest import PROJECT


def test_end_to_end_offline(tmp_path):
    provider = MockProvider([{"role": "assistant", "content": "已了解你的情况。"}])
    app = create_app(tmp_path / "pbutler.db", PROJECT / "agents" / "pregnancy.yaml",
                     provider=provider, data_dir=tmp_path / "agentdata")
    client = TestClient(app)
    assert client.get("/health").json()["ok"]
    due = (date.today() + timedelta(weeks=14)).isoformat()
    r = client.post("/api/profile", json={"user_id": "u1", "due_date": due,
                                          "conditions": ["GDM"]})
    assert r.status_code == 200
    r = client.post("/api/report", json={"user_id": "u1", "report_type": "ogtt",
                                         "exam_date": date.today().isoformat()})
    assert r.status_code == 200 and "GLU_2H" in r.json()["abnormal"]
    r = client.post("/api/chat", json={"user_id": "u1", "message": "糖耐结果怎么样"})
    assert r.status_code == 200 and not r.json()["red_flag"]
    r = client.post("/api/chat", json={"user_id": "u1", "message": "出血伴腹痛"})
    assert r.json()["red_flag"]
    r = client.get("/api/tasks", params={"user_id": "u1"})
    assert any("GLU_2H" in t["title"] for t in r.json())
    r = client.post("/api/scheduler/tick")
    assert r.status_code == 200
