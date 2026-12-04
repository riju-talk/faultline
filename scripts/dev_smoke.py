"""Dev helper: run a suite with the SIMULATED model into a throwaway DB and print the label grid."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from sqlmodel import Session, select  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.experiments.orchestrator import run_experiment  # noqa: E402
from app.storage.database import init_db, make_engine  # noqa: E402
from app.storage.models import Run  # noqa: E402

db = Path(__file__).resolve().parents[1] / "data" / "dev_smoke.db"
db.unlink(missing_ok=True)
eng = make_engine(f"sqlite:///{db.as_posix()}")
init_db(eng)
suite = sys.argv[1] if len(sys.argv) > 1 else "pilot"
eid = run_experiment(eng, Settings(_env_file=None), name="dev-smoke", suite=suite,
                     llm_cfg={"mode": "simulated", "model": "simulated-v1"}, workers=8)
with Session(eng) as s:
    for r in sorted(s.exec(select(Run).where(Run.experiment_id == eid)), key=lambda r: (r.task_id, r.agent_id, r.condition)):
        print(f"{r.task_id} {r.agent_id:16} {r.condition} ok={r.success!s:5} {r.failure_label:19} "
              f"ic={r.metrics.get('intervention_confirmed')!s:5} {str(r.metrics.get('error') or '')[:60]}")
