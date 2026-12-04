# CLAUDE.md — Working Agreement for FaultLine

FaultLine is a framework-independent reliability-testing platform for AI research agents (controlled fault injection, deterministic tool replay, repeated-run evaluation, trace inspection). Models: local open models (current study), Groq or the Bifrost gateway. Tavily = research retrieval (optional). Start at [SPEC.md](SPEC.md); details live in [docs/](docs/README.md).

## Precedence & context

Read order: [docs/decisions.md](docs/decisions.md) (ADRs win) → [docs/prd.md](docs/prd.md) → topic docs. Headline metric is **pass^k**, agents are subprocesses speaking JSONL, faults wrap the tool executor only, scoring is deterministic with a hand audit (no LLM judge this release, ADR-027). Ask the user about anything in [docs/open-questions.md](docs/open-questions.md) §A before depending on it.

## How to work

- **Phase-gated.** Implement only the phase the user asks for ([docs/prd.md](docs/prd.md) §6; `roadmap.md` is superseded). After each phase: run tests, show repo structure, explain key decisions, list deviations from spec, then **wait**.
- **Vertical slice first.** One task flowing agent → tool → events → evaluation → UI beats many disconnected modules.
- **Inspect before modifying.** Read the repo and relevant docs first. No empty placeholder modules.
- **Verify integrations.** Do not guess Bifrost or Tavily endpoints, auth, or request formats — check current official docs and record findings in [docs/integrations.md](docs/integrations.md).
- **Keep it simple.** Early-stage project; choose the simplest design that preserves experimental validity.

## Non-negotiable invariants

- Clean control (C0) runs never receive an injected fault.
- Every injected fault is recorded (fault id, params, seed, timestamp, original + transformed response refs).
- Cassettes are immutable; faults apply in a separate transformation layer after retrieval.
- Harness errors are never counted as agent failures; metrics use correct denominators.
- Every run ends with a final status; incomplete experiments never appear complete.
- No fabricated results. Any demo/seed data must be visibly marked **synthetic**.
- Never log or commit secrets. Replay mode must work without API keys where possible.
- Don't claim causality or statistical significance beyond what the analysis supports; use hedged language ("associated with", "trace supports").

## Stack

Python 3.12, FastAPI, Pydantic, SQLite (SQLModel/SQLAlchemy), asyncio, httpx, pytest, pydantic-settings, Typer (CLI), React + Vite + TypeScript in `web/` (UI, ADR-023).

## Doc conventions

- New specs go in `docs/` as kebab-case `.md`; add them to the tables in [SPEC.md](SPEC.md) and [docs/README.md](docs/README.md).
- When implementation deviates from a doc, log it in [docs/decisions.md](docs/decisions.md) and update the doc.
- Unresolved items go in [docs/open-questions.md](docs/open-questions.md).
