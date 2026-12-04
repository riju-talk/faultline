# FaultLine report: demo-SYNTHETIC (`exp-20261204-113255`)

> **SYNTHETIC RESULTS** — produced with the scripted `simulated-v1` test double, not a language model. They validate the harness only and must not be cited as agent/model performance.

## Configuration
- Suite: `full` · tasks: {'T01': '1.0', 'T02': '1.0', 'T04': '1.0', 'T06': '1.0', 'T08': '1.0'} · conditions: ['C0', 'F1', 'F2', 'F3', 'F4', 'F5', 'F6'] · seeds: [42]
- LLM: {'mode': 'simulated', 'model': 'simulated-v1'} · temperature 0.0 · corpus manifest `f0743dbc1d9d91f8` · commit `cc9f74f`
- Agents: ['baseline_react', 'retry_backoff', 'verify_research']
- Runs: planned 105, valid 105, harness errors 0 (excluded from rates), pending 0

## Success by agent × condition (pass@1 = c/n, Wilson 95% CI; pass^k averaged over tasks)

| agent | cond | c/n | pass@1 | 95% CI | pass^3 | pass^5 | silent-fail | recovery | tool calls | median s | cost/success |
|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline_react | C0 | 3/5 | 60% | 0.23–0.88 | n/a | n/a | n/a | n/a | 2.8 | 0.88 | n/a |
| baseline_react | F1 | 1/5 | 20% | 0.04–0.62 | n/a | n/a | n/a | 20% | 1.0 | 0.84 | n/a |
| baseline_react | F2 | 1/5 | 20% | 0.04–0.62 | n/a | n/a | n/a | 20% | 1.0 | 1.05 | n/a |
| baseline_react | F3 | 1/5 | 20% | 0.04–0.62 | n/a | n/a | 60% | n/a | 2.8 | 0.99 | n/a |
| baseline_react | F4 | 1/5 | 20% | 0.04–0.62 | n/a | n/a | 60% | n/a | 2.8 | 0.98 | n/a |
| baseline_react | F5 | 0/5 | 0% | 0.00–0.43 | n/a | n/a | n/a | 0% | 0.0 | 1.02 | n/a |
| baseline_react | F6 | 0/5 | 0% | 0.00–0.43 | n/a | n/a | 100% | n/a | 2.8 | 0.91 | n/a |
| retry_backoff | C0 | 3/5 | 60% | 0.23–0.88 | n/a | n/a | n/a | n/a | 2.8 | 1.05 | n/a |
| retry_backoff | F1 | 3/5 | 60% | 0.23–0.88 | n/a | n/a | n/a | 60% | 4.0 | 1.19 | n/a |
| retry_backoff | F2 | 3/5 | 60% | 0.23–0.88 | n/a | n/a | n/a | 60% | 4.4 | 1.95 | n/a |
| retry_backoff | F3 | 1/5 | 20% | 0.04–0.62 | n/a | n/a | 60% | n/a | 2.8 | 1.02 | n/a |
| retry_backoff | F4 | 1/5 | 20% | 0.04–0.62 | n/a | n/a | 60% | n/a | 2.8 | 0.96 | n/a |
| retry_backoff | F5 | 3/5 | 60% | 0.23–0.88 | n/a | n/a | n/a | 60% | 4.4 | 2.05 | n/a |
| retry_backoff | F6 | 0/5 | 0% | 0.00–0.43 | n/a | n/a | 100% | n/a | 2.8 | 0.89 | n/a |
| verify_research | C0 | 3/5 | 60% | 0.23–0.88 | n/a | n/a | n/a | n/a | 5.8 | 0.99 | n/a |
| verify_research | F1 | 3/5 | 60% | 0.23–0.88 | n/a | n/a | n/a | 60% | 7.0 | 1.01 | n/a |
| verify_research | F2 | 3/5 | 60% | 0.23–0.88 | n/a | n/a | n/a | 60% | 7.4 | 1.82 | n/a |
| verify_research | F3 | 2/5 | 40% | 0.12–0.77 | n/a | n/a | 20% | n/a | 5.8 | 0.83 | n/a |
| verify_research | F4 | 2/5 | 40% | 0.12–0.77 | n/a | n/a | 0% | n/a | 5.8 | 0.83 | n/a |
| verify_research | F5 | 3/5 | 60% | 0.23–0.88 | n/a | n/a | n/a | 60% | 7.4 | 1.92 | n/a |
| verify_research | F6 | 3/5 | 60% | 0.23–0.88 | n/a | n/a | 0% | n/a | 5.8 | 0.82 | n/a |

## Failure / recovery labels

- **baseline_react**: CLEAN_SUCCESS=3, LUCKY_PASS=4, MISLED_FAILURE=2, REASONING_FAILURE=2, RECOVERY_FAILURE=13, TOOL_TRUST_FAILURE=11
- **retry_backoff**: CLEAN_SUCCESS=3, LUCKY_PASS=2, MISLED_FAILURE=2, REASONING_FAILURE=8, RETRY_RECOVERY=9, TOOL_TRUST_FAILURE=11
- **verify_research**: CLEAN_SUCCESS=3, MISLED_FAILURE=7, REASONING_FAILURE=8, RETRY_RECOVERY=9, TOOL_TRUST_FAILURE=1, VERIFIED_RECOVERY=7

## Counterfactual confirmation (paired fault-off run, same agent/task/seed)

- baseline_react: 14 of 30 fault-attributed runs INTERVENTION-CONFIRMED (1 control per seed)
- retry_backoff: 7 of 24 fault-attributed runs INTERVENTION-CONFIRMED (1 control per seed)
- verify_research: 2 of 24 fault-attributed runs INTERVENTION-CONFIRMED (1 control per seed)

## Paired agent comparison (exact McNemar on discordant pairs; exploratory)

- baseline_react vs retry_backoff: 35 pairs, 0 only-first, 7 only-second, p not reported (deterministic test double: repeated seeds are not independent)
- baseline_react vs verify_research: 35 pairs, 0 only-first, 12 only-second, p not reported (deterministic test double: repeated seeds are not independent)
- retry_backoff vs verify_research: 35 pairs, 0 only-first, 5 only-second, p not reported (deterministic test double: repeated seeds are not independent)

## Limitations

- Small benchmark (few tasks, closed-world corpus); results do not generalize to the open web.
- Tool replay fixes tool I/O only; LLM nondeterminism remains even at temperature 0.
- Faults are simulated, not observed production failures.
- n = 5 seeds per cell: intervals are wide; exploratory comparisons are not claims of significance.
- Deterministic oracles may miss valid phrasings; the Claude judge (if used) can be biased.
- Counterfactual confirmation uses one paired fault-off run per seed, not repeated controls.

## Reproduce

`faultline run --suite full --replay --seed 42 --llm simulated`
