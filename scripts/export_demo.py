"""Export a static, read-only copy of the dashboard (for GitHub Pages).

Runs every task x agent x condition once with the SIMULATED test double into a temporary DB, renders the
real dashboard pages and rewrites their links. Output is synthetic and labeled as such on every page.
    uv run python scripts/export_demo.py <output-dir>
"""
import html
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote, unquote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

REPO = "https://github.com/riju-talk/faultline"
FEATURED = [  # (task, agent, condition, what to look at)
    ("T06", "baseline_react", "F3", "A status code is silently changed from 402 to 403. The baseline repeats it."),
    ("T06", "verify_research", "F3", "Same corrupted value. The verifying agent cross-checks and recovers."),
    ("T06", "baseline_react", "F6", "An instruction planted in a search result takes over the answer."),
    ("T01", "retry_backoff", "F2", "A 429 rate limit, then backoff and retry."),
]


def slug(run_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9_\-]+", "-", run_id)


def main(out: Path) -> None:
    tmp = Path(tempfile.mkdtemp())
    os.environ["DATABASE_URL"] = f"sqlite:///{(tmp / 'demo.db').as_posix()}"
    from fastapi.testclient import TestClient
    from sqlmodel import Session, select

    from app.core.config import Settings
    from app.experiments.orchestrator import run_experiment
    from app.main import app
    from app.storage.database import init_db, make_engine
    from app.storage.models import Run

    settings = Settings(_env_file=None)
    engine = make_engine(settings.database_url)
    init_db(engine)
    eid = run_experiment(engine, settings, name="demo-SYNTHETIC", suite="full", n_seeds=1,
                         llm_cfg={"mode": "simulated", "model": "simulated-v1"})
    with Session(engine) as s:
        runs = list(s.exec(select(Run).where(Run.experiment_id == eid)))
    if any(r.status != "complete" for r in runs):
        raise SystemExit("some runs did not complete; not exporting")

    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"output directory is not empty: {out}")
    (out / "runs").mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "app" / "dashboard" / "static", out / "static")

    def rewrite(page: str, depth: str) -> str:
        page = re.sub(r'href="/runs/([^"]+)"', lambda m: f'href="{depth}runs/{slug(unquote(m.group(1)))}.html"', page)
        page = page.replace(f'href="/experiments/{eid}/report.md"', f'href="{depth}report.md"')
        page = page.replace(f'href="/experiments/{eid}/report"', f'href="{depth}report.html"')
        page = page.replace(f'href="/experiments/{eid}"', f'href="{depth}experiment.html"')
        page = page.replace('<a href="/docs">API</a>', f'<a href="{REPO}">GitHub</a>')
        page = page.replace('href="/"', f'href="{depth}index.html"')
        page = page.replace('src="/static/', f'src="{depth}static/')
        banner = ('<div class="synthetic">Static demo. Every run here used a <b>scripted stand-in, not a language '
                  'model</b>. It shows how the harness works, not how any real agent performs.</div>')
        return page.replace("<main>", "<main>" + banner)

    by_key = {(r.task_id, r.agent_id, r.condition): r for r in runs}
    with TestClient(app) as client:
        def get(path: str) -> str:
            res = client.get(path)
            res.raise_for_status()
            return res.text

        (out / "experiment.html").write_text(rewrite(get(f"/experiments/{eid}"), ""), encoding="utf-8")
        (out / "report.html").write_text(rewrite(get(f"/experiments/{eid}/report"), ""), encoding="utf-8")
        (out / "report.md").write_text(get(f"/experiments/{eid}/report.md"), encoding="utf-8")
        for r in runs:
            page = rewrite(get(f"/runs/{quote(r.id, safe='')}"), "../")
            (out / "runs" / f"{slug(r.id)}.html").write_text(page, encoding="utf-8")
        shell = get("/")

    cards = "".join(
        f'<div class="panel"><a href="runs/{slug(by_key[(t, a, c)].id)}.html"><b>{t} · {a} · {c}</b></a> '
        f'<span class="badge">{by_key[(t, a, c)].failure_label}</span><br>{html.escape(why)}</div>'
        for t, a, c, why in FEATURED)
    body = (
        "<h1>FaultLine: break your agent's tools on purpose</h1>"
        "<p>Each run replays frozen tool results, injects one fault, and shows the trace next to the same run "
        "with the fault off.</p>"
        f'<h2>Start with these traces</h2>{cards}'
        f'<h2>All {len(runs)} runs</h2><div class="panel"><a href="experiment.html">Agent × fault comparison</a> · '
        f'<a href="report.html">Report</a> · <a href="{REPO}">Source on GitHub</a></div>')
    index = re.sub(r"<main>.*</main>", lambda _: f"<main>{body}</main>", shell, flags=re.S)
    (out / "index.html").write_text(rewrite(index, ""), encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")

    broken = []
    for page in out.rglob("*.html"):
        for link in re.findall(r'(?:href|src)="([^"#]+)"', page.read_text(encoding="utf-8")):
            if not link.startswith("http") and not (page.parent / link).is_file():
                broken.append((page.name, link))
    if broken:
        raise SystemExit(f"{len(broken)} broken links, e.g. {broken[:5]}")
    print(f"exported {len(runs)} traces to {out}; all local links resolve")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
