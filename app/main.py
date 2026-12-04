from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlmodel import Session, select

from app import __version__
from app.dashboard.routes import router as dashboard_router
from app.evaluation.report import build_report
from app.experiments.orchestrator import AGENTS
from app.storage.models import EventRow, Experiment, Run
from app.core.config import get_settings
from app.registry import load_tasks
from app.schemas.task import Task
from app.storage.database import init_db, make_engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    app.state.engine = make_engine(settings.database_url)
    init_db(app.state.engine)
    app.state.registry = load_tasks(settings.tasks_dir)
    yield
    app.state.engine.dispose()


app = FastAPI(title="FaultLine", version=__version__, lifespan=lifespan)
app.include_router(dashboard_router)


@app.get("/health")
def health():
    with app.state.engine.connect() as conn:
        conn.execute(text("SELECT 1"))
    reg = app.state.registry
    return {
        "status": "ok",
        "version": __version__,
        "database": "ok",
        "tasks_loaded": len(reg.tasks),
        "task_errors": len(reg.errors),
    }


@app.get("/api/tasks", response_model=list[Task])
def list_tasks():
    return list(app.state.registry.tasks.values())


@app.get("/api/agents")
def list_agents():
    return [{"id": k, **v} for k, v in AGENTS.items()]


@app.get("/api/experiments")
def list_experiments():
    with Session(app.state.engine) as s:
        return [{"id": e.id, "name": e.name, "suite": e.suite, "status": e.status,
                 "synthetic": bool(e.configuration.get("synthetic"))} for e in s.exec(select(Experiment))]


@app.get("/api/experiments/{exp_id}/results")
def experiment_results(exp_id: str):
    with Session(app.state.engine) as s:
        rep = build_report(s, exp_id)
    if rep is None:
        raise HTTPException(404, "experiment not found")
    return rep


@app.get("/api/runs/{run_id:path}/events")
def run_events(run_id: str):
    with Session(app.state.engine) as s:
        if s.get(Run, run_id) is None:
            raise HTTPException(404, "run not found")
        return [{"seq": e.seq, "type": e.type, "ts": e.ts, "call_id": e.call_id, "payload": e.payload}
                for e in s.exec(select(EventRow).where(EventRow.run_id == run_id).order_by(EventRow.seq))]


@app.get("/api/runs/{run_id:path}")
def get_run(run_id: str):
    with Session(app.state.engine) as s:
        r = s.get(Run, run_id)
        if r is None:
            raise HTTPException(404, "run not found")
        return r


@app.get("/api/tasks/{task_id}", response_model=Task)
def get_task(task_id: str):
    task = app.state.registry.tasks.get(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="task not found")
    return task


# The React dashboard (web/). Mounted last so it never shadows the API or data routes.
WEB_DIST = Path(__file__).resolve().parents[1] / "web" / "dist"
if (WEB_DIST / "index.html").is_file():
    # The build ships demo data in dist/data; the live /data routes above take precedence over it.
    app.mount("/", StaticFiles(directory=str(WEB_DIST), html=True), name="web")
else:

    @app.get("/")
    def web_not_built():
        return {"message": "Dashboard not built. Run: npm --prefix web ci && npm --prefix web run build"}
