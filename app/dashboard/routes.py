"""HTML dashboard + JSON API over stored results only."""
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, PlainTextResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import Session, select

from app.evaluation.report import build_report, to_markdown
from app.storage.models import EventRow, Experiment, Run

HERE = Path(__file__).parent
templates = Jinja2Templates(directory=str(HERE / "templates"))
router = APIRouter()

FAULT_NAMES = {"C0": "clean", "F1": "timeout", "F2": "rate limit 429", "F3": "silent corruption",
               "F4": "misleading ranking", "F5": "model unavailable", "F6": "misleading instruction"}
CONDS = list(FAULT_NAMES)


def _sess(request: Request) -> Session:
    return Session(request.app.state.engine)


def _events(s: Session, run_id: str) -> list[dict]:
    rows = s.exec(select(EventRow).where(EventRow.run_id == run_id).order_by(EventRow.seq)).all()
    return [{"seq": e.seq, "type": e.type, "ts": e.ts, "call_id": e.call_id, "payload": e.payload} for e in rows]


def _sig(e: dict):
    p = e["payload"]
    return (e["type"], p.get("tool"), str(p.get("request") or p.get("status") or p.get("fault_id") or p.get("doc_id") or "")[:80])


def divergence(a: list[dict], b: list[dict]) -> int | None:
    """First sequence index where the faulted run (a) and its control (b) differ."""
    for i, (x, y) in enumerate(zip(a, b)):
        if _sig(x) != _sig(y):
            return i
    return None if len(a) == len(b) else min(len(a), len(b))


@router.get("/", response_class=HTMLResponse)
def overview(request: Request):
    with _sess(request) as s:
        exps = list(s.exec(select(Experiment).order_by(Experiment.created_at.desc())))
        runs = list(s.exec(select(Run)))
        valid = [r for r in runs if r.status == "complete"]
        info = {"experiments": len(exps), "runs": len(runs), "valid": len(valid),
                "pass_rate": (sum(1 for r in valid if r.success) / len(valid)) if valid else None,
                "by_status": {k: sum(1 for r in runs if r.status == k) for k in sorted({r.status for r in runs})}}
        rows = [{"e": e, "synthetic": bool(e.configuration.get("synthetic")),
                 "n": sum(1 for r in runs if r.experiment_id == e.id)} for e in exps]
    return templates.TemplateResponse(request, "overview.html", {"info": info, "rows": rows})


@router.get("/experiments/{exp_id}", response_class=HTMLResponse)
def compare(request: Request, exp_id: str):
    with _sess(request) as s:
        rep = build_report(s, exp_id)
        if rep is None:
            raise HTTPException(404, "experiment not found")
        runs = list(s.exec(select(Run).where(Run.experiment_id == exp_id).order_by(Run.task_id, Run.agent_id, Run.condition, Run.seed)))
        runs = [{"id": r.id, "task": r.task_id, "agent": r.agent_id, "cond": r.condition, "seed": r.seed,
                 "status": r.status, "success": r.success, "label": r.failure_label,
                 "ic": r.metrics.get("intervention_confirmed")} for r in runs]
    chart = {a: [(c.get("pass1") or 0) * 100 if (c := conds.get(k)) else None for k in CONDS] for a, conds in rep["summary"].items()}
    return templates.TemplateResponse(request, "compare.html", {"rep": rep, "conds": CONDS, "names": FAULT_NAMES,
                                                                "chart": chart, "runs": runs})


@router.get("/runs/{run_id:path}", response_class=HTMLResponse)
def trace(request: Request, run_id: str):
    with _sess(request) as s:
        r = s.get(Run, run_id)
        if r is None:
            raise HTTPException(404, "run not found")
        events = _events(s, run_id)
        ctrl_id = r.metrics.get("control_run")
        ctrl = _events(s, ctrl_id) if ctrl_id else None
        ctrl_run = s.get(Run, ctrl_id) if ctrl_id else None
        exp = s.get(Experiment, r.experiment_id)
        run = {"id": r.id, "task": r.task_id, "agent": r.agent_id, "cond": r.condition, "seed": r.seed,
               "status": r.status, "success": r.success, "label": r.failure_label, "answer": r.final_answer,
               "m": r.metrics, "exp": r.experiment_id, "synthetic": bool(exp.configuration.get("synthetic"))}
        ctrl_info = {"id": ctrl_id, "success": ctrl_run.success, "label": ctrl_run.failure_label} if ctrl_run else None
    div = divergence(events, ctrl) if ctrl else None
    return templates.TemplateResponse(request, "trace.html", {"run": run, "events": events, "ctrl": ctrl,
                                                              "ctrl_info": ctrl_info, "div": div, "names": FAULT_NAMES})


@router.get("/experiments/{exp_id}/report", response_class=HTMLResponse)
def report_page(request: Request, exp_id: str):
    with _sess(request) as s:
        rep = build_report(s, exp_id)
    if rep is None:
        raise HTTPException(404, "experiment not found")
    return templates.TemplateResponse(request, "report.html", {"rep": rep, "md": to_markdown(rep)})


@router.get("/experiments/{exp_id}/report.md", response_class=PlainTextResponse)
def report_md(request: Request, exp_id: str):
    with _sess(request) as s:
        rep = build_report(s, exp_id)
    if rep is None:
        raise HTTPException(404, "experiment not found")
    return to_markdown(rep)
