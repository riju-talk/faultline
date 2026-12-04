# Pre-registration: local small-model study

> **Superseded 2026-12-04** by [experiments.md](experiments.md) section 11. Kept as the record of the stopped run.

Written 2026-12-04, after a 12-run Qwen probe and before the main runs. The probe is excluded from results.

## Changes made because of the probe
- Only the first JSON object of a reply is acted on; generation stops there.
- Token budget raised from 8000 to 24000 per run, for every agent.

## Design
Five models (docs/local-models.md) x 3 agents x 5 tasks x 7 conditions x 3 seeds = 1575 runs. Temperature 0.7,
seed recorded per call. Qwen and Phi run two agents at once, the others one (memory).

## Hypotheses
- H1: under quiet faults (F3, F4, F6) verify_research passes more often than baseline_react.
- H2: under loud faults (F1, F2) retry_backoff passes at least as often as baseline_react.

## Outcomes
- Primary: strict success (all oracle checks).
- Secondary, reported for every cell: answer correct (all checks except required citations).
- F5 is reported but not used to compare models.
- A model whose clean (C0) strict success is below 20% is reported as such, and its fault effects are not interpreted.

All models, agents and conditions are reported whatever the outcome. Comparisons are exploratory.
