"""Write the static site data (web/public/data) from stored, completed, real experiments.

    uv run python scripts/export_site.py exp-ID [exp-ID ...]

Reads DATABASE_URL. Every run of every listed experiment is exported with its full trace. Synthetic or unfinished
experiments are refused, so the site never shows a scripted test double or a partial experiment. The output folder
is replaced, so list every experiment the site should show.
"""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from sqlmodel import Session, select  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.dashboard import data  # noqa: E402
from app.storage.database import make_engine  # noqa: E402
from app.storage.models import Run  # noqa: E402

# Notes shown at the top of an experiment's limitations, by experiment-name prefix.
NOTES_BY_NAME = {
    "gate-v2-": ("Superseded gate on the 8 hand-written tutorial tasks, strict answer format (bar 40%). Kept as a "
                 "record; not a study result (docs/experiments.md section 13)."),
    "gate-hotpot-": ("Study gate: baseline agent, no faults, 60 HotpotQA questions x 3 repeats. A model enters the "
                     "study if at least 40% of runs are exact-match correct. Not pooled with study results."),
}
NOTES_BY_ID = {"exp-20261204-191530-qwen": "Ran before a harness fix: when the model omitted an optional answer "
               "field, the whole answer was discarded. Shown as run (9/40); re-scored with the fix it is 12/40."}


def write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8"))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ids", nargs="+", help="completed, non-synthetic experiment ids, in display order")
    args = ap.parse_args()
    out = ROOT / "web" / "public" / "data"
    bundles = {}
    with Session(make_engine(Settings().database_url)) as s:
        for eid in args.ids:  # check everything before touching the output folder
            b = data.experiment_data(s, eid)
            if b is None or b["report"]["experiment"]["synthetic"] or b["report"]["experiment"]["status"] != "complete":
                sys.exit(f"not a completed, real experiment: {eid}")
            bundles[eid] = b
        if out.exists():
            shutil.rmtree(out)  # generated files only
        entries, total = [], 0
        for eid, b in bundles.items():
            name = b["report"]["experiment"]["name"]
            notes = [n for p, n in NOTES_BY_NAME.items() if name.startswith(p)] + ([NOTES_BY_ID[eid]] if eid in NOTES_BY_ID else [])
            b["report"]["limitations"] = notes + b["report"]["limitations"]
            for row in b["runs"]:
                row["trace"] = True
            write(out / "experiments" / f"{eid}.json", b)
            for r in s.exec(select(Run).where(Run.experiment_id == eid)):
                write(out / "runs" / f"{data.slug(r.id)}.json", data.run_data(s, r.id))
                total += 1
            entries += [x for x in data.index_data(s)["experiments"] if x["id"] == eid]
        write(out / "index.json", {"experiments": entries})
    print(f"exported {len(bundles)} experiments, {total} runs to {out}")


if __name__ == "__main__":
    main()
