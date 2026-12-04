# FaultLine — Master Specification (v2 Index)

> **Start here (2026-12-04):** [docs/prd.md](docs/prd.md) (product and phases), [docs/experiments.md](docs/experiments.md), [docs/dataset.md](docs/dataset.md).

**Category:** AI Agent Reliability, Evaluation & Safety · **Primary:** Bifrost (LLM gateway) · **Secondary:** Tavily (research retrieval)
**Status:** Build specification, v2 (v1 spec + Research & Build Plan reconciled — see [docs/decisions.md](docs/decisions.md))

> **Precedence:** where documents disagree, [docs/decisions.md](docs/decisions.md) (ADRs) wins, then [docs/prd.md](docs/prd.md), then topic docs. Flag conflicts; don't silently pick.

## What FaultLine is

*Benchmark the agent, not the model.* A framework-independent reliability laboratory for AI research agents. Register any agent, run it against frozen research tasks under **seeded tool faults**, and obtain **pass^k under stress, cost-per-success, and intervention-confirmed failure diagnoses**.

Not an agent framework, not a tracing dashboard, not a model leaderboard, no composite score.

## Research question

How reliably do research agents complete evidence-dependent tasks when their external tools experience controlled failures? (Secondary: which faults hurt most; who detects/recovers; does verification cut silent failures; cost of recovery; can traces explain failures; run-to-run variance.)

## One-paragraph design

Agents are subprocesses speaking JSONL; tools are served over local HTTP by FaultLine, which replays frozen cassettes/corpus and injects seeded faults (C0, F1 timeout, F2 429, F3 silent corruption, F4 misleading ranking) at the tool boundary only; LLM traffic flows through Bifrost, Groq or local open models (ADR-024, ADR-025); Tavily records the corpus and supports live mode. Deterministic oracles score success; a pinned Claude judge scores groundedness (ADR-006; not built, under review as decision D5 in docs/prd.md); a decision-tree attribution assigns evidence-linked labels, upgraded to **INTERVENTION-CONFIRMED** by re-running with the fault off. Results land in SQLite and a FastAPI API and a React dashboard (ADR-023) centered on the trace explorer.

## Document map

| Doc | Contents |
|---|---|
| [docs/prd.md](docs/prd.md) | **PRD**: goals, personas, ranked requirements (MoSCoW), success metrics |
| [docs/decisions.md](docs/decisions.md) | ADRs and deviations (highest precedence) |
| [docs/open-questions.md](docs/open-questions.md) | Questions for the user, risk register |
| [docs/product.md](docs/product.md) | Problem, scope, non-goals |
| [docs/architecture.md](docs/architecture.md) | Subsystems, stack, layout, config, security |
| [docs/integrations.md](docs/integrations.md) | Bifrost & Tavily contracts (unverified until filled) |
| [docs/agents.md](docs/agents.md) | AgentContract and strategies |
| [docs/cassettes.md](docs/cassettes.md) | Corpus, cassettes, replay |
| [docs/fault-injection.md](docs/fault-injection.md) | Fault conditions and rules |
| [docs/benchmarks.md](docs/benchmarks.md) | Superseded by [dataset.md](docs/dataset.md)|
| [docs/methodology.md](docs/methodology.md) | Superseded by [experiments.md](docs/experiments.md)|
| [docs/pre-registration.md](docs/pre-registration.md) | Superseded by [experiments.md](docs/experiments.md)|
| [docs/failure-attribution.md](docs/failure-attribution.md) | Labels, decision tree, counterfactuals |
| [docs/data-model.md](docs/data-model.md) | Events, DB, REST API |
| [docs/dashboard-cli.md](docs/dashboard-cli.md) | UI and CLI |
| [docs/testing.md](docs/testing.md) | Superseded by [experiments.md](docs/experiments.md)|
| [docs/roadmap.md](docs/roadmap.md) | Superseded by [prd.md](docs/prd.md)|
| [docs/demo.md](docs/demo.md) | Live demo and screenshots |
| [docs/reproduction.md](docs/reproduction.md) | Reproduction steps (fill as built) |
| [docs/local-models.md](docs/local-models.md) | Running small open models on a local GPU |
| [docs/pre-registration-local.md](docs/pre-registration-local.md) | Superseded by [experiments.md](docs/experiments.md)|
| [docs/plan-v2.md](docs/plan-v2.md) | Superseded by [prd.md](docs/prd.md)|
| [docs/experiments.md](docs/experiments.md) | **Current:** experiment methodology and QA |
| [docs/dataset.md](docs/dataset.md) | **Current:** tasks, corpus and fault scripts |

## Engineering principles

1. Vertical slice first. 2. Don't overengineer. 3. Integrations behind adapters. 4. Persist full run config. 5. Never mutate evidence. 6. Harness errors ≠ agent failures. 7. Every metric/label links to events. 8. No fabricated results. 9. Verify integration docs, don't guess. 10. Test each stage; stay runnable. 11. Protect the trace explorer + counterfactual diff. 12. Document limitations.

## MVP definition of done

See [docs/prd.md](docs/prd.md) §5 MUST list (M1–M16). The headline demo: clean vs poisoned replay → counterfactual diff showing `TOOL_TRUST_FAILURE, INTERVENTION-CONFIRMED` → comparison heatmap → `faultline run --suite full --replay --seed 42` reproducing offline.
