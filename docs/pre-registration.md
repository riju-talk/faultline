# Pre-Registration

> **Superseded 2026-12-04** by [experiments.md](experiments.md) section 11.

**Freeze this file (commit + hash it) BEFORE launching the main grid.** After freezing, add results only in a separate "Results addendum" section; never edit hypotheses. Status: **DRAFT — not frozen.**

## Hypotheses

- **H1:** Under quiet faults (F3, F4), success: verify-agent > retry-agent > baseline; silent-failure rate lowest for verify.
- **H2:** Under loud faults (F1, F2), recovery: retry-agent ≥ verify-agent > baseline.
- **H3:** Verify-agent costs more per run but less per *success* under quiet faults.
- **H4 (exploratory):** The pass^5 gap between agents widens under faults relative to clean.

## Frozen design

- Agents: A ReAct · B +retry/backoff · C +verify (one codebase, config flags).
- 8 tasks × 5 conditions (C0, F1–F4) × 5 seeds × 3 agents = 600 runs; n=5, k = 1..5.
- Replay mode; same seeds across agents (paired).
- Tests: Wilson 95% CI (pass@1); bootstrap CI (pass^5, cost-per-success; 10k resamples, fixed seed); paired exact McNemar on discordant (task, condition, seed) pairs, α = 0.05. Exploratory results labeled as such.
- All conditions and agents reported regardless of outcome. Contradicting results are published.

## Recorded at freeze

Commit hash: _TBD_ · Model ids & params: _TBD_ · Judge model + prompt hash: _TBD_ · Price catalog: _TBD_ · Cassette checksums: _TBD_ · Date/time frozen: _TBD_

## Results addendum

_(empty — populate only from stored experiment ids)_
