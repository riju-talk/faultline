# FaultLine Docs Index

Living documentation. Add new docs here as the project grows.

| Doc | Purpose |
|---|---|
| [prd.md](prd.md) | **PRD** — ranked requirements, success metrics |
| [pre-registration.md](pre-registration.md) | Hypotheses and frozen design |
| [product.md](product.md) | Problem, users, scope, non-goals |
| [architecture.md](architecture.md) | Subsystems, stack, repo layout, config, security |
| [integrations.md](integrations.md) | Bifrost & Tavily integration contracts |
| [agents.md](agents.md) | Agent contract and strategies |
| [cassettes.md](cassettes.md) | Record/replay design |
| [fault-injection.md](fault-injection.md) | Fault conditions and rules |
| [benchmarks.md](benchmarks.md) | Task suite and schema |
| [methodology.md](methodology.md) | Experiments, metrics, scientific integrity |
| [failure-attribution.md](failure-attribution.md) | Labels and attribution rules |
| [data-model.md](data-model.md) | Events, DB schema, REST API |
| [dashboard-cli.md](dashboard-cli.md) | UI and CLI |
| [testing.md](testing.md) | Test strategy and invariants |
| [roadmap.md](roadmap.md) | Phases |
| [demo.md](demo.md) | Live demo, screenshots, real command output |
| [reproduction.md](reproduction.md) | Reproduction instructions |
| [local-models.md](local-models.md) | Small open models on a local GPU |
| [decisions.md](decisions.md) | Decision log / spec deviations |
| [open-questions.md](open-questions.md) | Open questions and risks |

## Adding a doc

1. Create `docs/<kebab-case>.md` with a one-paragraph purpose at top.
2. Add it to this table and to the map in [../SPEC.md](../SPEC.md).
3. If it changes or contradicts an existing doc, note it in [decisions.md](decisions.md).
