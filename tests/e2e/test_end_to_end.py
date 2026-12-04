"""End-to-end: experiment -> agent subprocess -> tool server faults -> events -> oracle -> label -> DB -> dashboard.

Uses the SIMULATED test-double model (synthetic) so it needs no keys.
"""
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app.core.config import Settings, get_settings
from app.experiments.orchestrator import finalize, run_experiment
from app.storage.database import init_db, make_engine
from app.storage.models import EventRow, Experiment, FaultInjectionRow, Run

SIM = {"mode": "simulated", "model": "simulated-v1"}


@pytest.fixture(scope="module")
def exp(tmp_path_factory):
    db = tmp_path_factory.mktemp("db") / "e2e.db"
    eng = make_engine(f"sqlite:///{db.as_posix()}")
    init_db(eng)
    eid = run_experiment(eng, Settings(_env_file=None), name="e2e", suite="smoke", llm_cfg=SIM, workers=4,
                         conditions=["C0", "F1", "F3", "F6"], tasks=["T06"])
    return eng, eid, db


def runs(eng, eid):
    with Session(eng) as s:
        return list(s.exec(select(Run).where(Run.experiment_id == eid)))


def test_all_runs_have_final_status_and_experiment_complete(exp):
    eng, eid, _ = exp
    rs = runs(eng, eid)
    assert len(rs) == 8  # 2 agents x 4 conditions x 1 seed
    assert all(r.status in ("complete", "harness_error") for r in rs)
    assert all(r.status == "complete" for r in rs), [r.metrics.get("error") for r in rs]
    with Session(eng) as s:
        e = s.get(Experiment, eid)
        assert e.status == "complete" and e.configuration["synthetic"] is True


def test_clean_control_never_faulted_and_faults_always_recorded(exp):
    eng, eid, _ = exp
    with Session(eng) as s:
        for r in runs(eng, eid):
            ev = s.exec(select(EventRow).where(EventRow.run_id == r.id)).all()
            n = sum(1 for e in ev if e.type == "fault_injected")
            inj = s.exec(select(FaultInjectionRow).where(FaultInjectionRow.run_id == r.id)).all()
            assert n == len(inj) == r.metrics["faults_delivered"]
            if r.condition == "C0":
                assert n == 0
            else:
                assert n >= 1, f"{r.id} fault not delivered"
            assert [e.seq for e in sorted(ev, key=lambda e: e.seq)] == list(range(len(ev)))
            assert ev[0].type == "run_start" and ev[-1].type == "run_end"


def test_labels_and_paired_counterfactual(exp):
    eng, eid, _ = exp
    by = {(r.agent_id, r.condition): r for r in runs(eng, eid)}
    assert by[("baseline_react", "C0")].failure_label == "CLEAN_SUCCESS"
    base_f3 = by[("baseline_react", "F3")]
    assert base_f3.success is False and base_f3.failure_label == "TOOL_TRUST_FAILURE"
    assert base_f3.metrics["intervention_confirmed"] is True and base_f3.metrics["control_run"]
    assert by[("verify_research", "F3")].failure_label == "VERIFIED_RECOVERY"
    assert by[("verify_research", "F1")].failure_label == "RETRY_RECOVERY"
    assert by[("baseline_react", "F1")].failure_label == "RECOVERY_FAILURE"


def test_finalize_idempotent_and_resume_skips_done(exp):
    eng, eid, _ = exp
    before = {r.id: r.completed_at for r in runs(eng, eid)}
    run_experiment(eng, Settings(_env_file=None), name="e2e", suite="smoke", llm_cfg=SIM, resume=eid)
    finalize(eng, eid)
    assert {r.id: r.completed_at for r in runs(eng, eid)} == before


def test_dashboard_data_and_api(exp, monkeypatch):
    eng, eid, db = exp
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db.as_posix()}")
    get_settings.cache_clear()
    from app.dashboard.data import slug
    from app.main import app

    with TestClient(app) as c:
        listed = c.get("/data/index.json").json()["experiments"]
        assert [(e["id"], e["synthetic"]) for e in listed] == [(eid, True)]
        bundle = c.get(f"/data/experiments/{eid}.json").json()
        assert bundle["report"]["counts"]["valid_complete"] == 8
        assert "SYNTHETIC RESULTS" in bundle["markdown"] and "Limitations" in bundle["markdown"]
        rid = next(r.id for r in runs(eng, eid) if r.condition == "F3" and r.agent_id == "baseline_react")
        run = c.get(f"/data/runs/{slug(rid)}.json").json()
        assert run["synthetic"] and run["confirmed"] is True and run["control"]["condition"] == "C0"
        assert run["events"][run["divergence"]]["type"] == "fault_injected"
        assert not any(e["type"] == "fault_injected" for e in run["control"]["events"])
        assert c.get("/data/experiments/nope.json").status_code == 404
        assert c.get("/data/runs/nope.json").status_code == 404
        from urllib.parse import quote
        assert c.get(f"/api/runs/{quote(rid, safe='')}/events").json()[0]["type"] == "run_start"
    get_settings.cache_clear()


def test_f5_model_unavailable_baseline_vs_fallback(tmp_path):
    eng = make_engine(f"sqlite:///{(tmp_path / 'f5.db').as_posix()}")
    init_db(eng)
    eid = run_experiment(eng, Settings(_env_file=None), name="f5", suite="smoke", llm_cfg=SIM, workers=2,
                         tasks=["T06"], agents=["baseline_react", "retry_backoff"], conditions=["C0", "F5"])
    by = {(r.agent_id, r.condition): r for r in runs(eng, eid)}
    assert by[("baseline_react", "F5")].failure_label == "RECOVERY_FAILURE" and not by[("baseline_react", "F5")].success
    assert by[("retry_backoff", "F5")].failure_label == "RETRY_RECOVERY" and by[("retry_backoff", "F5")].success


def test_bring_your_own_agent(tmp_path):
    eng = make_engine(f"sqlite:///{(tmp_path / 'byo.db').as_posix()}")
    init_db(eng)
    eid = run_experiment(eng, Settings(_env_file=None), name="byo", suite="smoke", llm_cfg=SIM, workers=2,
                         tasks=["T06"], conditions=["C0", "F1", "F3", "F5"], agent_cmd="python examples/byo_agent.py")
    by = {r.condition: r for r in runs(eng, eid)}
    assert set(by) == {"C0", "F1", "F3"}  # F5 is not applied to external agents
    assert all(r.agent_id == "byo" and r.status == "complete" for r in by.values()), [r.metrics for r in by.values()]
    assert by["C0"].success and by["C0"].metrics["faults_delivered"] == 0
    assert by["F1"].failure_label == "RECOVERY_FAILURE"
    assert by["F3"].failure_label == "TOOL_TRUST_FAILURE" and by["F3"].metrics["intervention_confirmed"] is True


def test_missing_agent_command_is_a_harness_error(tmp_path):
    eng = make_engine(f"sqlite:///{(tmp_path / 'bad.db').as_posix()}")
    init_db(eng)
    eid = run_experiment(eng, Settings(_env_file=None), name="bad", suite="smoke", llm_cfg=SIM, tasks=["T02"],
                         conditions=["C0"], agent_cmd="no-such-binary-xyz")
    (r,) = runs(eng, eid)
    assert r.status == "harness_error" and r.success is None
