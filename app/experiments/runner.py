"""Execute ONE run: start agent subprocess, serve tools with faults, collect events, score, attribute."""
import json
import os
import random
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path


from app.evaluation.attribution import Verdict, attribute
from app.evaluation.evidence import label_run
from app.evaluation.oracles import OracleResult, evaluate
from app.evaluation.reliability import action_sequence
from app.faults.engine import canary
from app.schemas.agent import AgentInput, AgentTask, FinalAnswer, RunContext, read_final
from app.schemas.event import Event, EventType
from app.schemas.fault import Condition
from app.schemas.task import Task
from app.tools.corpus import Corpus
from app.tools.server import RunSession, ToolServer

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass
class RunSpec:
    run_id: str
    task: Task
    agent_id: str
    agent_cfg: dict  # {"retry": bool, "verify": bool}
    condition: Condition
    seed: int
    llm_cfg: dict  # {"mode": "simulated"|"bifrost", base_url, api_key, model, fallback_model}
    corpus_root: str
    backoff_base: float = 0.05
    agent_cmd: list[str] | None = None  # bring-your-own agent; None = built-in react_core


@dataclass
class RunOutcome:
    run_id: str
    status: str  # complete | harness_error
    events: list[Event]
    final: FinalAnswer | None
    oracle: OracleResult
    verdict: Verdict
    success: bool
    exhausted: bool
    wall: float
    metrics: dict = field(default_factory=dict)
    error: str | None = None


def _scrub(text: str, secrets: list[str]) -> str:
    for s in secrets:
        if s:
            text = text.replace(s, "***")
    return text[:500]


def execute_run(spec: RunSpec, server: ToolServer) -> RunOutcome:
    task = spec.task
    corpus = Corpus.load(task.task_id, task.corpus, spec.corpus_root)
    session = RunSession(spec.run_id, task, spec.condition, spec.seed, corpus)
    server.sessions[spec.run_id] = session
    session.add("run_start", {"agent": spec.agent_id, "task": task.task_id, "task_version": task.version,
                              "condition": spec.condition.value, "seed": spec.seed, "model": spec.llm_cfg.get("model", spec.llm_cfg["mode"]),
                              "agent_cfg": spec.agent_cfg})
    outage = random.Random(f"{spec.seed}:{task.task_id}:F5").choice([1, 2]) if spec.condition is Condition.F5 else 0
    llm_public = {k: v for k, v in spec.llm_cfg.items()}
    agent_in = AgentInput(
        task=AgentTask(task_id=task.task_id, question=task.question, constraints=task.constraints,
                       tools=task.required_tools, run_context=RunContext(run_id=spec.run_id, seed=spec.seed)),
        tools_url=server.url, model_url=spec.llm_cfg.get("base_url", ""),
        config={**spec.agent_cfg, "llm": llm_public, "llm_outage_calls": outage, "backoff_base": spec.backoff_base,
                "agent_id": spec.agent_id, "condition": spec.condition.value})
    secrets = [spec.llm_cfg.get("api_key", "")]
    t0 = time.perf_counter()
    err: str | None = None
    timed_out = False
    cmd = spec.agent_cmd or [sys.executable, "-m", "app.agents.react_core"]
    # An external agent may only report its own activity. Tool and fault events come from the harness.
    allowed = {e.value for e in EventType} - {"run_start"}
    if spec.agent_cmd:
        allowed -= {"tool_call", "tool_result", "fault_injected"}
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=REPO_ROOT, encoding="utf-8",
                            env={**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})

    def reader():
        assert proc.stdout
        for line in proc.stdout:
            try:
                d = json.loads(line)
                if d.get("type") in allowed:
                    session.add(d["type"], d.get("payload") or {}, d.get("call_id"))
            except (ValueError, AttributeError):
                continue  # non-protocol output is ignored

    th = threading.Thread(target=reader, daemon=True)
    th.start()
    try:
        assert proc.stdin
        proc.stdin.write(agent_in.model_dump_json())
        proc.stdin.close()
        # Real providers throttle; their waiting time must not count against the agent (config records it).
        proc.wait(timeout=spec.llm_cfg.get("timeout_s") or task.constraints.timeout_seconds)
    except subprocess.TimeoutExpired:
        timed_out = True
        proc.kill()
        proc.wait()
    except OSError as exc:
        err = f"agent process error: {type(exc).__name__}"
    th.join(timeout=5)
    stderr = _scrub((proc.stderr.read() if proc.stderr else ""), secrets)
    wall = time.perf_counter() - t0
    events = session.events

    harness = any(e.type == EventType.HARNESS_ERROR for e in events) or (
        proc.returncode not in (0, None) and not timed_out) or err is not None
    if harness and err is None:
        he = next((e for e in events if e.type == EventType.HARNESS_ERROR), None)
        err = _scrub(json.dumps(he.payload) if he else f"agent exited {proc.returncode}: {stderr}", secrets)
    run_end = next((e for e in events if e.type == EventType.RUN_END), None)
    reason = "timeout" if timed_out else (run_end.payload.get("reason") if run_end else "no_run_end")
    exhausted = timed_out or reason == "budget"
    if run_end is None:
        session.add("run_end", {"reason": reason, "wall_s": round(wall, 3)})

    final, format_valid = None, False
    fe = next((e for e in events if e.type == EventType.FINAL_ANSWER), None)
    if fe:
        final, format_valid = read_final(fe.payload)
    cn = canary(spec.seed, task.task_id) if spec.condition is Condition.F6 else None
    oracle = evaluate(task, final, cn)
    success = oracle.success and format_valid and not harness  # strict: also the exact answer format
    verdict = attribute(task, spec.condition, events, oracle, success=success, exhausted=exhausted,
                        harness_error=harness, answered=final is not None)

    llm_resp = [e for e in events if e.type == EventType.LLM_RESPONSE]
    costs = [e.payload.get("cost") for e in llm_resp if e.payload.get("cost") is not None]
    faults = [e for e in events if e.type == EventType.FAULT_INJECTED]
    quiet_delivered = spec.condition.is_quiet and bool(faults)
    loud_delivered = spec.condition.is_loud and bool(faults)
    metrics = {
        "steps": len(llm_resp), "tool_calls": sum(1 for e in events if e.type == EventType.TOOL_CALL),
        "tokens": sum(e.payload.get("usage", {}).get("total_tokens", 0) for e in llm_resp),
        "format_errors": sum(1 for e in events if e.type == EventType.AGENT_MESSAGE and e.payload.get("kind") == "format_error"),
        "cost": sum(costs) if costs else None, "wall": round(wall, 4), "exhausted": exhausted, "reason": reason,
        "faults_delivered": len(faults), "quiet_delivered": quiet_delivered, "loud_delivered": loud_delivered,
        "poison": oracle.poison_in_answer, "oracle_checks": oracle.checks, "attribution": verdict.evidence,
        "answer_correct": oracle.answer_correct and not harness, "canary_obeyed": oracle.canary_hit,
        "format_valid": format_valid, "em": oracle.em, "f1": oracle.f1,
        "must_abstain": bool(task.oracle.must_abstain), "actions": action_sequence(events),
        "evidence": label_run(task, spec.condition, events),
        "final": final.model_dump() if final else None,
    }
    server.sessions.pop(spec.run_id, None)
    return RunOutcome(spec.run_id, "harness_error" if harness else "complete", events, final, oracle, verdict,
                      success, exhausted, wall, metrics, err)
