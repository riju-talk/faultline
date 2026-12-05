"""JSON the React dashboard reads. Served live by FastAPI and exported as static files for the hosted demo."""
from sqlmodel import Session, select

from app.evaluation.oracles import answer_correct
from app.evaluation.report import build_report, to_markdown
from app.storage.models import EventRow, Experiment, Run


def slug(run_id: str) -> str:
    return run_id.replace("|", "~")  # reversible and safe in file names and URLs


def unslug(value: str) -> str:
    return value.replace("~", "|")


def _events(s: Session, run_id: str) -> list[dict]:
    rows = s.exec(select(EventRow).where(EventRow.run_id == run_id).order_by(EventRow.seq)).all()
    return [{"seq": e.seq, "type": e.type, "payload": e.payload} for e in rows]


def _sig(e: dict):
    p = e["payload"]
    return (e["type"], p.get("tool"), str(p.get("request") or p.get("status") or p.get("fault_id") or p.get("doc_id") or "")[:80])


def divergence(faulted: list[dict], control: list[dict]) -> int | None:
    """First index where the faulted run and its fault-off control differ."""
    for i, (x, y) in enumerate(zip(faulted, control)):
        if _sig(x) != _sig(y):
            return i
    return None if len(faulted) == len(control) else min(len(faulted), len(control))


def outcome(r: Run) -> str | None:
    """correct | wrong | malformed (ended with an answer that failed the format) | no_answer (budget or error)."""
    if r.status != "complete":
        return None
    m = r.metrics
    if m.get("answer_correct", answer_correct(m.get("oracle_checks") or [])):
        return "correct"
    if m.get("final"):
        return "wrong"
    return "malformed" if m.get("reason") == "final" else "no_answer"


def _summary_row(r: Run) -> dict:
    m = r.metrics
    return {"id": slug(r.id), "task": r.task_id, "agent": r.agent_id, "condition": r.condition, "seed": r.seed,
            "status": r.status, "success": r.success, "label": r.failure_label,
            "confirmed": m.get("intervention_confirmed"), "outcome": outcome(r),
            "tokens": m.get("tokens"), "tool_calls": m.get("tool_calls"), "steps": m.get("steps"),
            "wall": m.get("wall"), "format_errors": m.get("format_errors")}


def index_data(s: Session) -> dict:
    out = []
    for e in s.exec(select(Experiment).order_by(Experiment.created_at.desc())):
        runs = list(s.exec(select(Run).where(Run.experiment_id == e.id)))
        valid = [r for r in runs if r.status == "complete"]
        out.append({"id": e.id, "name": e.name, "suite": e.suite, "status": e.status, "runs": len(runs),
                    "valid": len(valid), "passed": sum(1 for r in valid if r.success),
                    "correct": sum(1 for r in valid if outcome(r) == "correct"),
                    "synthetic": bool(e.configuration.get("synthetic")),
                    "model": (e.configuration.get("llm") or {}).get("model", "")})
    return {"experiments": out}


def experiment_data(s: Session, exp_id: str) -> dict | None:
    report = build_report(s, exp_id)
    if report is None:
        return None
    runs = s.exec(select(Run).where(Run.experiment_id == exp_id).order_by(Run.task_id, Run.agent_id, Run.condition, Run.seed))
    return {"report": report, "markdown": to_markdown(report), "runs": [_summary_row(r) for r in runs]}


def run_data(s: Session, run_id: str) -> dict | None:
    r = s.get(Run, run_id)
    if r is None:
        return None
    events = _events(s, run_id)
    control = None
    ctrl_id = r.metrics.get("control_run")
    if ctrl_id and (c := s.get(Run, ctrl_id)):
        control = {**_summary_row(c), "events": _events(s, ctrl_id)}
    exp = s.get(Experiment, r.experiment_id)
    return {**_summary_row(r), "experiment": r.experiment_id, "synthetic": bool(exp.configuration.get("synthetic")),
            "answer": r.final_answer, "metrics": r.metrics, "events": events, "control": control,
            "divergence": divergence(events, control["events"]) if control else None}
