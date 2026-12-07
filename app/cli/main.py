import sys
from pathlib import Path

import typer

from app.core.config import get_settings
from app.registry import load_tasks

app = typer.Typer(help="FaultLine reliability laboratory", no_args_is_help=True)
tasks_app = typer.Typer(help="Benchmark task commands", no_args_is_help=True)
corpus_app = typer.Typer(help="Corpus / cassette commands", no_args_is_help=True)
app.add_typer(tasks_app, name="tasks")
app.add_typer(corpus_app, name="corpus")
app.add_typer(corpus_app, name="cassettes")  # alias used in the spec: `faultline cassettes verify`


@tasks_app.command("validate")
def tasks_validate(tasks_dir: str = typer.Option(None, help="Override TASKS_DIR")):
    """Validate all benchmark task definitions."""
    result = load_tasks(tasks_dir or get_settings().tasks_dir)
    for tid in sorted(result.tasks):
        typer.echo(f"OK    {tid}  {result.tasks[tid].title}")
    for name, msg in result.errors.items():
        typer.echo(f"FAIL  {name}: {msg}")
    typer.echo(f"{len(result.tasks)} valid, {len(result.errors)} invalid")
    raise typer.Exit(code=0 if result.ok else 1)


@corpus_app.command("verify")
def corpus_verify():
    """Check corpus integrity against MANIFEST.json checksums and that every task's docs exist."""
    from app.tools.corpus import Corpus, CorpusError, verify_manifest

    s = get_settings()
    problems = verify_manifest(s.corpus_dir)
    reg = load_tasks(s.tasks_dir)
    for t in reg.tasks.values():
        try:
            Corpus.load(t.task_id, t.corpus, s.corpus_dir)
        except CorpusError as exc:
            problems.append(str(exc))
    for p in problems:
        typer.echo(f"FAIL  {p}")
    typer.echo("corpus OK" if not problems else f"{len(problems)} problem(s)")
    raise typer.Exit(code=0 if not problems else 1)


@corpus_app.command("record")
def corpus_record(task_id: str, query: list[str] = typer.Option(..., "--query", "-q"), max_results: int = 3):
    """LIVE mode: record Tavily search results into the frozen corpus (uses TAVILY_API_KEY credits)."""
    from app.integrations.tavily import TavilyAdapter, TavilyError, record_to_corpus

    s = get_settings()
    try:
        new = record_to_corpus(TavilyAdapter(s.tavily_api_key.get_secret_value()), task_id, query, Path(s.corpus_dir), max_results)
    except (ValueError, TavilyError) as exc:
        typer.echo(f"error: {exc}")
        raise typer.Exit(1)
    typer.echo(f"recorded {len(new)} docs: {new}. Add their ids to benchmarks/tasks/{task_id}.json `corpus`, then re-run `faultline corpus verify`.")


@app.command()
def doctor():
    """Check environment configuration and integration readiness."""
    s = get_settings()
    ok = True

    def line(name, good, msg=""):
        nonlocal ok
        typer.echo(f"{'OK  ' if good else 'WARN'}  {name}{(' - ' + msg) if msg else ''}")

    line("python >= 3.12", sys.version_info >= (3, 12), sys.version.split()[0])
    reg = load_tasks(s.tasks_dir)
    line("tasks", reg.ok and bool(reg.tasks), f"{len(reg.tasks)} valid")
    from app.tools.corpus import verify_manifest

    probs = verify_manifest(s.corpus_dir)
    line("corpus integrity", not probs, "; ".join(probs[:3]))
    line("replay mode (no keys needed)", True, "default")
    line("Bifrost configured", bool(s.bifrost_base_url and s.bifrost_model), "BIFROST_BASE_URL / BIFROST_MODEL (needed for real agents)")
    if s.bifrost_base_url:
        import httpx

        try:
            r = httpx.get(s.bifrost_base_url.rstrip("/") + "/", timeout=3)
            line("Bifrost reachable", r.status_code < 500, f"HTTP {r.status_code}")
        except httpx.HTTPError as exc:
            line("Bifrost reachable", False, type(exc).__name__)
    line("Groq key (--llm groq)", bool(s.groq_api_key.get_secret_value()), "GROQ_API_KEY")
    line("Tavily key (record/live only)", bool(s.tavily_api_key.get_secret_value()), "TAVILY_API_KEY")
    typer.echo("Use --llm simulated for an offline, SYNTHETIC harness check.")


@app.command()
def run(suite: str = typer.Option("smoke", help="smoke | pilot | full"),
        replay: bool = typer.Option(True, "--replay/--live", help="replay frozen corpus (default); live = use `corpus record`"),
        seed: int = typer.Option(42, help="base seed; seeds = base..base+n-1"),
        llm: str = typer.Option("bifrost", help="bifrost | groq | simulated (synthetic test double)"),
        workers: int = 8, name: str = typer.Option("", help="experiment name"),
        tasks: str = typer.Option("", help="comma list, e.g. T01,T06"),
        agents: str = typer.Option("", help="comma list"), conditions: str = typer.Option("", help="comma list"),
        seeds: int = typer.Option(0, help="override number of seeds"),
        resume: str = typer.Option("", help="resume experiment id"),
        agent_cmd: str = typer.Option("", help="run YOUR agent instead, e.g. 'python examples/byo_agent.py'")):
    """Execute an experiment suite and persist results."""
    from app.experiments.orchestrator import SUITES, run_experiment
    from app.storage.database import init_db, make_engine

    if not replay:
        typer.echo("Live tool mode is recording-only: use `faultline corpus record`. Experiments always replay the frozen corpus.")
        raise typer.Exit(2)
    if suite not in SUITES:
        typer.echo(f"unknown suite {suite!r}; choose from {list(SUITES)}")
        raise typer.Exit(2)
    s = get_settings()
    if agent_cmd and llm != "simulated":
        typer.echo("note: your agent receives the Bifrost settings in its stdin config.")
    if llm == "simulated":
        llm_cfg = {"mode": "simulated", "model": "simulated-v1"}
        typer.echo("NOTE: simulated model => results are SYNTHETIC (harness validation only).")
    elif llm == "groq":
        if not s.groq_api_key.get_secret_value():
            typer.echo("GROQ_API_KEY is not set: add it to .env (see .env.example).")
            raise typer.Exit(2)
        llm_cfg = {"mode": "groq", "api_key": s.groq_api_key.get_secret_value(), "model": s.groq_model, "timeout_s": 900}
    elif llm != "bifrost":
        typer.echo(f"unknown --llm {llm!r}")
        raise typer.Exit(2)
    else:
        if not (s.bifrost_base_url and s.bifrost_model):
            typer.echo("Bifrost not configured: set BIFROST_BASE_URL and BIFROST_MODEL (see .env.example), or use --llm simulated.")
            raise typer.Exit(2)
        llm_cfg = {"mode": "bifrost", "base_url": s.bifrost_base_url, "api_key": s.bifrost_api_key.get_secret_value(),
                   "model": s.bifrost_model}
    engine = make_engine(s.database_url)
    init_db(engine)
    split = lambda v: [x.strip() for x in v.split(",") if x.strip()] or None  # noqa: E731
    exp_id = run_experiment(engine, s, name=name or f"{suite}-{llm}", suite=suite, llm_cfg=llm_cfg, base_seed=seed,
                            workers=workers, tasks=split(tasks), agents=split(agents), conditions=split(conditions),
                            n_seeds=seeds or None, resume=resume or None, agent_cmd=agent_cmd or None,
                            progress=lambda d, t: typer.echo(f"\r  {d}/{t} runs", nl=False))
    typer.echo(f"\nexperiment {exp_id} finished. `faultline report {exp_id}` or `faultline serve`.")


@app.command()
def report(experiment_id: str, out: str = typer.Option("", help="write markdown to this file")):
    """Generate a report from stored results."""
    from sqlmodel import Session

    from app.evaluation.report import build_report, to_markdown
    from app.storage.database import init_db, make_engine

    engine = make_engine(get_settings().database_url)
    init_db(engine)
    with Session(engine) as s:
        rep = build_report(s, experiment_id)
    if rep is None:
        typer.echo("experiment not found")
        raise typer.Exit(1)
    md = to_markdown(rep)
    if out:
        Path(out).write_text(md, encoding="utf-8")
        typer.echo(f"wrote {out}")
    else:
        typer.echo(md)


audit_app = typer.Typer(help="Hand audit of the automatic scoring", no_args_is_help=True)
app.add_typer(audit_app, name="audit")


@audit_app.command("sample")
def audit_sample(experiment_id: str, out: str = typer.Option("audit.csv"), n: int = 30, seed: int = 7,
                 site: str = typer.Option("https://faultline-demo-beta.vercel.app", help="base URL for trace links")):
    """Write a CSV of n runs (stratified by condition) for a person to check."""
    from sqlmodel import Session, select

    from app.dashboard.data import slug
    from app.evaluation.audit import sample, write_sheet
    from app.storage.database import init_db, make_engine
    from app.storage.models import Run

    tasks = load_tasks(get_settings().tasks_dir).tasks
    engine = make_engine(get_settings().database_url)
    init_db(engine)
    with Session(engine) as s:
        rows = []
        for r in s.exec(select(Run).where(Run.experiment_id == experiment_id, Run.status == "complete")):
            m, t = r.metrics or {}, tasks.get(r.task_id)
            rows.append({"run_id": r.id, "trace_url": f"{site}/#/run/{slug(r.id)}", "task": r.task_id,
                         "condition": r.condition, "agent": r.agent_id, "seed": r.seed,
                         "gold": t.oracle.gold_answer if t else "", "answer": ((m.get("final") or {}).get("answer") or "")[:300],
                         "auto_correct": int(bool(m.get("answer_correct"))),
                         "auto_evidence_label": (m.get("evidence") or {}).get("label") or ""})
    picked = sample(rows, n, seed)
    write_sheet(Path(out), picked)
    typer.echo(f"wrote {len(picked)} runs to {out}. Fill human_correct (1/0) and, for F3 runs, human_evidence_label.")


@audit_app.command("agreement")
def audit_agreement(sheet: str):
    """Agreement between the filled-in sheet and the automatic scoring."""
    import json

    from app.evaluation.audit import agreement

    typer.echo(json.dumps(agreement(Path(sheet)), indent=2))


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000):
    """Start the web application."""
    import uvicorn

    uvicorn.run("app.main:app", host=host, port=port)
