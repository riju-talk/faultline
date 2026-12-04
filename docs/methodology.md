# Methodology

> **Superseded 2026-12-04** by [experiments.md](experiments.md).

## Experiment design

Full target: 3 agents × 8 tasks × 5 conditions (C0, F1–F4) × 5 seeds = **600 runs**. A target, not a prerequisite for a usable prototype.

### Stages

1. **Unit validation** — task files, cassettes, fault transforms, agent interfaces, scoring.
2. **Smoke** — 1 task, 1 agent, 1 condition, 1 seed.
3. **Pilot** — 2 tasks, 3 agents, 5 conditions, 1 seed; inspect traces manually.
4. **Main** — full matrix, only after pilot is stable and cost/runtime acceptable.
5. **Reproducibility check** — repeat selected experiments with same task/agent/model config/cassette/fault config/seed; compare and document residual nondeterminism.

### Fairness — document for every comparison

Model config, token/step/timeout budgets, tool availability, task versions, cassette versions, fault config, number of trials. Don't compare results from differing conditions as equivalent.

## Metrics (report multiple dimensions; no single arbitrary score)

- **Success rate** = successful runs / total *valid* runs (harness errors excluded).
- **pass@1** = c/n.
- **pass^k (headline, ADR-002)** = C(c,k)/C(n,k) = P(all k trials succeed); n=5, k=1..5, averaged over tasks, per (agent, condition). Bootstrap CI (10k resamples, fixed seed).
- *pass@k* (secondary, labeled) = 1 − C(n−c, k)/C(n, k) = P(at least one of k succeeds); shown only for contrast.
- **Task success** = all deterministic oracle checks pass; groundedness (Claude judge) is reported separately and never gates success.
- **Paired agent comparison**: exact McNemar on discordant (task, condition, seed) pairs.
- **Fault detection (quiet)**: poisoned fact absent from answer AND a post-fault re-query/cross-check event exists. **Silent failure rate** = poison in final answer / quiet faults injected (deterministic match). **Recovery rate (loud)** = fault-affected runs succeeding after post-fault retry / fault-affected runs.
- **Groundedness** — supported / unsupported / contradicted / uncited claims; explicit task-specific rules.
- **Citation validity** — presence, URL validity, evidence relevance, claim-to-source support. A working URL ≠ support.
- **Efficiency** — tool calls, steps, tokens, total/median/P95 latency (if sample allows), cost per run and per successful run (only when usage + pricing known; never estimate otherwise).
- **Recovery** — fault detection rate; recovery rate; silent failure rate (incorrect answer without acknowledging uncertainty/failure); retry efficiency; degradation = SuccessRate_clean − SuccessRate_faulted, per fault type.

## Statistics

Report sample sizes and raw counts beside percentages. Wilson intervals for binary rates; bootstrap for suitable repeated-run metrics; paired comparisons when runs share task/cassette/seed. Treat small-sample results as exploratory. **Never claim significance without an appropriate analysis.**

## Scientific integrity

- Distinguish measured evidence from hypotheses.
- Every report includes: software version/commit, benchmark & task versions, agent versions, model config, fault config, seeds, cassette ids, run counts, failed/incomplete runs.
- **No fabricated results.** Synthetic demo data must be visibly marked. Don't invent improvements, accuracy, cost savings, recovery rates, significance, or comparisons to published benchmarks.

## Limitations to document

Small benchmark · limited task diversity · model nondeterminism · provider changes · oracle limitations · evaluator bias · simulated vs real-world faults · few repeated trials.
