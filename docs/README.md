# FaultLine Docs Index

> **Start here (2026-12-04):** [prd.md](prd.md) (product and phases), [experiments.md](experiments.md), [dataset.md](dataset.md).

Living documentation. Add new docs here as the project grows.

| Doc | Purpose |
|---|---|
| [prd.md](prd.md) | **PRD** — ranked requirements, success metrics |
| [pre-registration.md](pre-registration.md) | Superseded by [experiments.md](experiments.md)|
| [product.md](product.md) | Problem, users, scope, non-goals |
| [architecture.md](architecture.md) | Subsystems, stack, repo layout, config, security |
| [integrations.md](integrations.md) | Bifrost & Tavily integration contracts |
| [agents.md](agents.md) | Agent contract and strategies |
| [cassettes.md](cassettes.md) | Record/replay design |
| [fault-injection.md](fault-injection.md) | Fault conditions and rules |
| [benchmarks.md](benchmarks.md) | Superseded by [dataset.md](dataset.md)|
| [methodology.md](methodology.md) | Superseded by [experiments.md](experiments.md)|
| [failure-attribution.md](failure-attribution.md) | Labels and attribution rules |
| [data-model.md](data-model.md) | Events, DB schema, REST API |
| [dashboard-cli.md](dashboard-cli.md) | UI and CLI |
| [testing.md](testing.md) | Superseded by [experiments.md](experiments.md)|
| [roadmap.md](roadmap.md) | Superseded by [prd.md](prd.md)|
| [demo.md](demo.md) | Live demo, screenshots, real command output |
| [reproduction.md](reproduction.md) | Reproduction instructions |
| [local-models.md](local-models.md) | Small open models on a local GPU |
| [pre-registration-local.md](pre-registration-local.md) | Superseded by [experiments.md](experiments.md)|
| [plan-v2.md](plan-v2.md) | Superseded by [prd.md](prd.md)|
| [experiments.md](experiments.md) | **Current:** experiment methodology and QA |
| [dataset.md](dataset.md) | **Current:** tasks, corpus and fault scripts |
| [decisions.md](decisions.md) | Decision log / spec deviations |
| [open-questions.md](open-questions.md) | Open questions and risks |

## Adding a doc

1. Create `docs/<kebab-case>.md` with a one-paragraph purpose at top.
2. Add it to this table and to the map in [../SPEC.md](../SPEC.md).
3. If it changes or contradicts an existing doc, note it in [decisions.md](decisions.md).
