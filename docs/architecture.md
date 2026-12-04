# Architecture

## Subsystems

1. **Experiment Manager** — create experiments; select suites, agents, fault conditions; configure seeds; manage repeated trials; track status; persist metadata.
2. **Agent Execution Runtime** — start agents, pass tasks, enforce timeouts and step/token budgets, capture output and errors, emit standardized events.
3. **Tool Gateway** — consistent tool interface, route research queries, record requests/responses, support replay, apply faults before results reach agents.
4. **Fault Injection Engine** — deterministic, seeded, recorded faults at the tool boundary; preserves originals; never mutates cassettes. See [fault-injection.md](fault-injection.md).
5. **Evaluation & Attribution Engine** — oracle scoring, citation validation, claim checking, metrics, clean-vs-faulted comparison, failure labels. See [failure-attribution.md](failure-attribution.md).
6. **Dashboard & Trace Explorer** — see [dashboard-cli.md](dashboard-cli.md).

## Data flow

```text
Experiment Manager + Benchmark Registry
        -> Execution Scheduler -> Agent Runtime -> Standard Agent Interface
Agent -> LLM Gateway (Bifrost)
Agent -> Tool Interface -> Fault Injection Layer -> Cassette Recorder
      -> Replay / Live mode -> Tavily / other tools
Event Recorder -> Evaluation/Scoring -> Failure Attribution
      -> SQLite -> FastAPI -> Dashboard
```

Key ordering rule: **cassette retrieval first, fault transformation second**, so faults are an observable layer over immutable evidence.

## Tech stack

| Layer | Choice |
|---|---|
| Language | Python 3.12 |
| API | FastAPI + Pydantic + pydantic-settings |
| DB | SQLite via SQLModel/SQLAlchemy (keep repository interfaces modular for PostgreSQL later) |
| Async/HTTP | asyncio, httpx |
| Tests | pytest |
| CLI | Typer |
| UI | Jinja2, HTMX, Chart.js, Tailwind or light custom CSS |

Don't spend excessive time on frontend infrastructure.

## v2 architectural notes (ADR-003/004/005/008)

- Agents are **subprocesses** (JSONL stdout); tools over local HTTP; models via Bifrost OpenAI-compatible endpoint. See [agents.md](agents.md).
- Fault middleware wraps the **tool executor only**.
- Orchestrator: asyncio worker pool (semaphore 8), seeds, per-run checkpoint → crash-resumable grid. No Celery/Redis/Postgres.
- Layout below is the v1 target; v2 adds `contract/`, `tasks/`, `cassettes/`, `results/`, `examples/byo_agent.py`, and `agents/adapters/`. Reconcile at Phase 1 and log in decisions.md.

## Target repository layout

Implement incrementally; avoid empty modules.

```text
faultline/
├── README.md  SPEC.md  CLAUDE.md  pyproject.toml  .env.example  .gitignore
├── app/
│   ├── main.py
│   ├── api/          experiments, runs, tasks, reports
│   ├── core/         config, logging, exceptions
│   ├── experiments/  manager, scheduler, runner
│   ├── agents/       base, protocol, react, retry, verify
│   ├── integrations/ bifrost, tavily
│   ├── tools/        gateway, cassette, recorder, replay
│   ├── faults/       base, engine, timeout, rate_limit, corruption, ranking
│   ├── evaluation/   evaluator, oracles, metrics, citations, attribution
│   ├── storage/      database, models, repositories
│   ├── schemas/      task, agent, event, experiment
│   ├── dashboard/    routes, templates/
│   └── cli/          main
├── benchmarks/       tasks/T01..T08.json, cassettes/, suites/
├── tests/            unit/, integration/, e2e/
├── scripts/          seed_demo.py, validate_benchmark.py
├── data/.gitkeep
└── docs/
```

## Configuration

Environment variables (`.env.example`):

```dotenv
APP_ENV=development
DATABASE_URL=sqlite:///./faultline.db
BIFROST_BASE_URL=
BIFROST_API_KEY=
BIFROST_MODEL=
TAVILY_API_KEY=
DEFAULT_EXECUTION_MODE=replay
DEFAULT_RANDOM_SEED=42
MAX_AGENT_STEPS=12
MAX_AGENT_TOKENS=8000
MAX_RUN_TIMEOUT_SECONDS=120
```

Rules: never commit `.env` or keys; never log secrets; validate required config at startup with useful errors; replay mode works without external keys wherever possible.

## Security & reliability

Validate external tool responses · sanitize rendered content · no arbitrary shell execution · timeouts on subprocesses · limit agent output size · protect credentials · restrict cassette file paths · validate imported task definitions · handle malformed agent output · record infrastructure errors separately. Arbitrary user-supplied agents (if ever supported) run in subprocess isolation with strict resource limits, never inside the FastAPI process.
