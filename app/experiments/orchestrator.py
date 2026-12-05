"""Experiment orchestration: grid, worker pool (8), persistence, resume, counterfactual pairing."""
import os
import queue
import shlex
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from sqlalchemy import Engine
from sqlmodel import Session, select

from app import __version__
from app.core.config import Settings
from app.evaluation.attribution import intervention_confirmed
from app.experiments.runner import RunSpec, execute_run
from app.registry import load_tasks
from app.schemas.fault import Condition
from app.storage.models import EventRow, Experiment, FaultInjectionRow, Run, TaskRow
from app.tools.corpus import manifest_hash
from app.tools.server import ToolServer

AGENTS = {
    "baseline_react": {"retry": False, "verify": False, "strategy": "A: baseline ReAct"},
    "retry_backoff": {"retry": True, "verify": False, "strategy": "B: + retry/backoff/fallback"},
    "verify_research": {"retry": True, "verify": True, "strategy": "C: + verify/untrusted-data guard"},
    "spotlight": {"retry": False, "verify": False, "spotlight": True, "strategy": "D: tool output marked as data"},
}
ALL_CONDITIONS = [c.value for c in Condition]
SUITES = {  # (tasks or None=all, agents, conditions, n_seeds)
    "smoke": (["T01"], ["baseline_react", "verify_research"], ["C0", "F3"], 1),
    "pilot": (["T01", "T06"], list(AGENTS), ALL_CONDITIONS, 1),
    "full": (None, list(AGENTS), ALL_CONDITIONS, 5),
}
_write_lock = threading.Lock()


def _git_commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=5).stdout.strip() or "no-git"
    except Exception:
        return "no-git"


def plan_runs(suite: str, task_ids: list[str], base_seed: int, tasks_override=None, agents_override=None,
              conds_override=None, n_seeds_override=None):
    t, a, c, n = SUITES[suite]
    tasks = tasks_override or t or task_ids
    return (tasks, agents_override or a, conds_override or c, list(range(base_seed, base_seed + (n_seeds_override or n))))


def parse_agent_cmd(command: str) -> list[str]:
    parts = [p.strip('"') for p in shlex.split(command, posix=os.name != "nt")]
    if not parts:
        raise ValueError("empty agent command")
    if parts[0] in ("python", "python3"):
        parts[0] = sys.executable
    return parts


def run_experiment(engine: Engine, settings: Settings, *, name: str, suite: str, llm_cfg: dict, base_seed: int = 42,
                   workers: int = 8, tasks: list[str] | None = None, agents: list[str] | None = None,
                   conditions: list[str] | None = None, n_seeds: int | None = None, resume: str | None = None,
                   progress=None, agent_cmd: str | None = None) -> str:
    reg = load_tasks(settings.tasks_dir)
    if not reg.ok:
        raise RuntimeError(f"invalid tasks: {reg.errors}")
    t_ids, a_ids, c_ids, seeds = plan_runs(suite, sorted(reg.tasks), base_seed, tasks, agents, conditions, n_seeds)
    registry = dict(AGENTS)
    if agent_cmd:
        # Run only the external agent. F5 (model outage) needs agent cooperation, so it is not applied.
        registry["byo"] = {"retry": False, "verify": False, "strategy": "bring your own", "cmd": agent_cmd}
        a_ids = ["byo"]
        c_ids = [c for c in c_ids if c != "F5"]
    missing = [t for t in t_ids if t not in reg.tasks]
    if missing:
        raise RuntimeError(f"unknown tasks: {missing}")
    if llm_cfg.get("token_budget"):  # same for every agent; recorded under "budgets"
        for t in t_ids:
            task = reg.tasks[t]
            reg.tasks[t] = task.model_copy(update={"constraints": task.constraints.model_copy(
                update={"max_tokens": int(llm_cfg["token_budget"])})})
    synthetic = llm_cfg["mode"] == "simulated"
    exp_id = resume or f"exp-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}"
    corpus_root = settings.corpus_dir
    with Session(engine) as s:
        exp = s.get(Experiment, exp_id)
        if exp is None:
            cfg = {"suite": suite, "synthetic": synthetic, "mode": "replay", "llm": {k: v for k, v in llm_cfg.items() if k != "api_key"},
                   "agents": {a: registry[a] for a in a_ids}, "tasks": {t: reg.tasks[t].version for t in t_ids},
                   "conditions": c_ids, "seeds": seeds, "corpus_manifest": manifest_hash(corpus_root),
                   "software": __version__, "commit": _git_commit(), "temperature": llm_cfg.get("temperature", 0.0),
                   "budgets": {t: reg.tasks[t].constraints.model_dump() for t in t_ids}, "workers": workers}
            exp = Experiment(id=exp_id, name=name, suite=suite, configuration=cfg, status="running")
            s.add(exp)
            for t in t_ids:
                tk = reg.tasks[t]
                if s.get(TaskRow, (t, tk.version)) is None:
                    s.add(TaskRow(id=t, version=tk.version, title=tk.title, definition=tk.model_dump(mode="json")))
            for t in t_ids:
                for a in a_ids:
                    for c in c_ids:
                        for sd in seeds:
                            s.add(Run(id=f"{exp_id}|{a}|{t}|{c}|{sd}", experiment_id=exp_id, task_id=t, agent_id=a,
                                      condition=c, seed=sd, status="pending"))
        else:
            exp.status = "running"
            s.add(exp)
            # Resuming also retries harness errors (infrastructure failures, e.g. an exhausted provider quota).
            for r in s.exec(select(Run).where(Run.experiment_id == exp_id, Run.status == "harness_error")):
                for model in (EventRow, FaultInjectionRow):
                    for row in s.exec(select(model).where(model.run_id == r.id)):
                        s.delete(row)
                r.status, r.success, r.failure_label, r.final_answer, r.metrics = "pending", None, None, None, {}
                s.add(r)
        s.commit()
        todo = [r.id for r in s.exec(select(Run).where(Run.experiment_id == exp_id, Run.status.in_(["pending", "running"])))]
        cfg = exp.configuration

    server = ToolServer().start()
    done = [0]
    # Several local model servers: each in-flight run gets one to itself.
    endpoints: queue.Queue = queue.Queue()
    for url in llm_cfg.get("base_urls", []):
        endpoints.put(url)
    if llm_cfg.get("base_urls"):
        workers = len(llm_cfg["base_urls"])

    def work(run_id: str):
        with Session(engine) as s:
            r = s.get(Run, run_id)
            r.status, r.started_at = "running", datetime.now(timezone.utc)
            s.add(r)
            s.commit()
            agent = cfg["agents"][r.agent_id]
            spec = RunSpec(run_id, reg.tasks[r.task_id], r.agent_id,
                           {k: agent[k] for k in ("retry", "verify")}, Condition(r.condition), r.seed,
                           dict(llm_cfg), corpus_root,
                           agent_cmd=parse_agent_cmd(agent["cmd"]) if agent.get("cmd") else None)
        endpoint = endpoints.get() if llm_cfg.get("base_urls") else None
        if endpoint:
            spec.llm_cfg["base_url"] = endpoint
        try:
            out = execute_run(spec, server)
        except Exception as exc:  # harness failure, never blamed on the agent
            with _write_lock, Session(engine) as s:
                r = s.get(Run, run_id)
                r.status, r.failure_label, r.completed_at = "harness_error", "HARNESS_ERROR", datetime.now(timezone.utc)
                r.metrics = {"error": f"{type(exc).__name__}: {str(exc)[:200]}"}
                s.add(r)
                s.commit()
            return
        finally:
            if endpoint:
                endpoints.put(endpoint)
        with _write_lock, Session(engine) as s:
            r = s.get(Run, run_id)
            r.status, r.completed_at = out.status, datetime.now(timezone.utc)
            r.final_answer = out.final.answer if out.final else None
            r.success = out.success if out.status == "complete" else None
            r.failure_label = out.verdict.label
            r.metrics = {**out.metrics, "error": out.error}
            s.add(r)
            for e in out.events:
                s.add(EventRow(run_id=run_id, seq=e.seq, type=e.type.value, ts=e.ts, call_id=e.call_id, payload=e.payload))
                if e.type.value == "fault_injected":
                    p = e.payload
                    s.add(FaultInjectionRow(run_id=run_id, fault_id=str(p.get("fault_id")), seed=r.seed,
                                            call_index=int(p.get("call_index", 0)), configuration=p,
                                            original_response_ref=f"event:{e.seq}:before", transformed_response_ref=f"event:{e.seq}:after"))
            s.commit()
        done[0] += 1
        if progress:
            progress(done[0], len(todo))

    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(work, todo))
    finally:
        server.stop()
    finalize(engine, exp_id)
    return exp_id


def finalize(engine: Engine, exp_id: str) -> None:
    """Pair every faulted run with its fault-off control; set experiment status honestly."""
    with Session(engine) as s:
        runs = list(s.exec(select(Run).where(Run.experiment_id == exp_id)))
        ctrl = {(r.agent_id, r.task_id, r.seed): r for r in runs if r.condition == "C0" and r.status == "complete"}
        for r in runs:
            if r.status != "complete" or r.condition == "C0":
                continue
            c = ctrl.get((r.agent_id, r.task_id, r.seed))
            ic = intervention_confirmed(bool(r.success), r.failure_label or "", None if c is None else bool(c.success))
            r.metrics = {**r.metrics, "intervention_confirmed": ic, "control_run": c.id if c else None, "counterfactual_repeats": 1 if c else 0}
            s.add(r)
        exp = s.get(Experiment, exp_id)
        unfinished = [r for r in runs if r.status in ("pending", "running")]
        exp.status = "incomplete" if unfinished else "complete"
        exp.completed_at = None if unfinished else datetime.now(timezone.utc)
        s.add(exp)
        s.commit()
