import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import get_settings
from app.storage.models import Experiment, Run


@pytest.fixture
def client(tasks_dir, tmp_path, monkeypatch):
    monkeypatch.setenv("TASKS_DIR", str(tasks_dir))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path / 'test.db'}")
    get_settings.cache_clear()
    from app.main import app

    with TestClient(app) as c:
        yield c
    get_settings.cache_clear()


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok" and body["tasks_loaded"] == 1 and body["task_errors"] == 0


def test_tasks_endpoints(client):
    assert client.get("/api/tasks").json()[0]["task_id"] == "T99"
    assert client.get("/api/tasks/T99").status_code == 200
    assert client.get("/api/tasks/T42").status_code == 404


def test_db_roundtrip_and_fk(client):
    from app.main import app

    with Session(app.state.engine) as s:
        s.add(Experiment(id="e1", name="n", suite="smoke"))
        s.add(Run(id="r1", experiment_id="e1", task_id="T99", agent_id="a", condition="C0", seed=42))
        s.commit()
        assert s.exec(select(Run)).one().status == "pending"
