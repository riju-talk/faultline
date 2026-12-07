# FaultLine specification

FaultLine measures how research agents behave when their tools fail or mislead. Agents run as subprocesses that
speak JSONL. FaultLine serves their tools over local HTTP from a frozen corpus and injects one seeded fault at a time
at the tool boundary (timeouts, rate limits, a silently changed value, a misleading ranking, an injected
instruction). Every faulted run has a paired run with the fault off. Answers are scored deterministically; runs,
events and labels are stored in SQLite and browsed in a React dashboard.

Not an agent framework, not a model leaderboard, no composite score.

- Requirements and phases: [docs/prd.md](docs/prd.md)
- Study design and pre-registration: [docs/experiments.md](docs/experiments.md)
- Data: [docs/dataset.md](docs/dataset.md)
- All documents: [docs/README.md](docs/README.md). [docs/decisions.md](docs/decisions.md) takes precedence.
