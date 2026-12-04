"""Regenerate the hosted demo's data (web/public/data) from a fresh SIMULATED run.

Runs every task x agent x condition once with the scripted test double into a temporary DB and writes the
same JSON the live dashboard serves. Output is synthetic and flagged as such.
    uv run python scripts/export_demo.py [--real EXPERIMENT_ID]
--real also publishes that stored experiment (from DATABASE_URL), listed first.
"""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from sqlmodel import Session, select  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.dashboard import data  # noqa: E402
from app.experiments.orchestrator import run_experiment  # noqa: E402
from app.storage.database import init_db, make_engine  # noqa: E402
from app.storage.models import Run  # noqa: E402


def write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8"))


def main() -> None:
    out = ROOT / "web" / "public" / "data"
    db = Path(tempfile.mkdtemp()) / "demo.db"
    engine = make_engine(f"sqlite:///{db.as_posix()}")
    init_db(engine)
    eid = run_experiment(engine, Settings(_env_file=None), name="demo-SYNTHETIC", suite="full", n_seeds=1,
                         llm_cfg={"mode": "simulated", "model": "simulated-v1"})
    with Session(engine) as s:
        runs = list(s.exec(select(Run).where(Run.experiment_id == eid)))
        if any(r.status != "complete" for r in runs):
            raise SystemExit("some runs did not complete; not exporting")
        if out.exists():
            shutil.rmtree(out)  # generated files only
        write(out / "index.json", data.index_data(s))
        write(out / "experiments" / f"{eid}.json", data.experiment_data(s, eid))
        for r in runs:
            write(out / "runs" / f"{data.slug(r.id)}.json", data.run_data(s, r.id))
        synthetic_index = data.index_data(s)["experiments"]
    total = len(runs)
    if "--real" in sys.argv:
        real_id = sys.argv[sys.argv.index("--real") + 1]
        with Session(make_engine(Settings().database_url)) as s:
            bundle = data.experiment_data(s, real_id)
            if bundle is None or bundle["report"]["experiment"]["synthetic"] or bundle["report"]["experiment"]["status"] != "complete":
                raise SystemExit("--real needs a completed, non-synthetic experiment id")
            real_runs = list(s.exec(select(Run).where(Run.experiment_id == real_id)))
            write(out / "experiments" / f"{real_id}.json", bundle)
            for r in real_runs:
                write(out / "runs" / f"{data.slug(r.id)}.json", data.run_data(s, r.id))
            entry = [e for e in data.index_data(s)["experiments"] if e["id"] == real_id]
        write(out / "index.json", {"experiments": entry + synthetic_index})
        total += len(real_runs)
    print(f"exported {total} runs to {out}")


if __name__ == "__main__":
    main()
