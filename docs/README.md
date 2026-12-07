# Docs

Where documents disagree, [decisions.md](decisions.md) wins, then [prd.md](prd.md), then the topic docs.

| Doc | Contents |
|---|---|
| [prd.md](prd.md) | Product, requirements, phases, decisions D1–D5 |
| [experiments.md](experiments.md) | Study design, metrics, statistics, pre-registration, QA |
| [dataset.md](dataset.md) | Study set (HotpotQA) and tutorial set, fault rules |
| [decisions.md](decisions.md) | Architecture decision records and deviations |
| [open-questions.md](open-questions.md) | Open questions and risks |
| [architecture.md](architecture.md) | Subsystems, stack, layout, configuration, security |
| [agents.md](agents.md) | Agent contract and the four strategies |
| [fault-injection.md](fault-injection.md) | Fault conditions and injection rules |
| [failure-attribution.md](failure-attribution.md) | Failure labels and the attribution tree |
| [cassettes.md](cassettes.md) | Closed-world corpus and replay |
| [data-model.md](data-model.md) | Events, database schema, REST API |
| [dashboard-cli.md](dashboard-cli.md) | Dashboard and CLI |
| [integrations.md](integrations.md) | Bifrost, Groq and Tavily contracts |
| [local-models.md](local-models.md) | Running open models on a local GPU |
| [reproduction.md](reproduction.md) | How to reproduce a result |

New docs: `docs/<kebab-case>.md`, one purpose paragraph at the top, a row in this table, and an ADR if it changes an
earlier decision.
