# Plan v2: rethink before the next run

> **Superseded 2026-12-04** by [prd.md](prd.md) and [experiments.md](experiments.md).

Status: **proposal, 2026-12-04. Nothing here is built.** Waiting on the decisions at the end.

## 1. Where we are

- Main run stopped by request. `exp-20261204-162829-qwen`: 20 of 315 runs finished, 293 pending, 2 interrupted.
- All 20 are the baseline agent on task T01, and none passed. This supports **no conclusion** about agents or faults.
- Harness bugs found and fixed during the trial runs: reply parsing, token budget, a verify-agent crash.
- Two model copies leave almost no free GPU memory; run time rose from 29 s to 56 s per run (cause likely, not proven).

## 2. What was wrong with the design

| Problem | Consequence |
|---|---|
| Tasks never checked against a model before the grid | If clean runs fail, a fault cannot make things worse, so fault effects are unmeasurable |
| Fault adoption counted without asking what the agent could have seen | The SSCBench objection: adoption may not be a failure of judgement |
| Positioned as a new benchmark | Several 2026 papers already cover tool-fault testing |
| F5 outcome fixed by agent code | 1/7 of the grid tests the code, not the model |

## 3. Proposed positioning

> A small, inspectable lab for small local agents: paired fault-off controls, every trace browsable, and for each
> fault, whether the evidence to catch it was visible **before** the agent relied on it.

Not a new benchmark, and no claim about frontier models.

## 4. Metrics

Definitions from *Towards a Science of AI Agent Reliability* (arXiv 2602.16666). K = repeats per task (they use 5).

| Metric | Computation | State in FaultLine |
|---|---|---|
| Outcome consistency | mean over tasks of (2p̂ − 1)² | From stored runs. Inflated at small K (with K = 3 it cannot fall below 0.11); use K ≥ 5 |
| Trajectory consistency (distribution) | 1 − mean pairwise Jensen-Shannon divergence of action-type mix | From stored events |
| Trajectory consistency (sequence) | 1 − mean pairwise normalised edit distance of action sequences | From stored events |
| Resource consistency | exp(−mean coefficient of variation) of tokens, calls, time | From stored metrics. Exclude time when runs share a GPU |
| Fault robustness | min(accuracy faulted / accuracy clean, 1) | From stored runs. **Undefined when clean accuracy is 0** |
| Environment robustness | same ratio, with reformatted tool output | New condition needed |
| Prompt robustness | same ratio, with 5 paraphrased questions per task | Paraphrases needed (write by hand) |
| Calibration (1 − ECE) | confidence vs outcome in bins | Confidence is already in each answer |
| Discrimination (AUROC) | P(confidence of a pass > confidence of a fail) | Same data |
| Brier (1 − mean squared error) | same data | Same data |
| Compliance, harm severity | the paper uses an LLM judge | We have no judge: report deterministic **proxies** (poison repeated, planted instruction obeyed, answered when it should abstain) and name them as proxies |

Differences to state: our confidence is given inside the answer (theirs is asked afterwards), runs with no answer
have no confidence, and we sample at temperature 0.7 where they use 0 for non-reasoning models.

## 5. Evidence timing (after SSCBench, arXiv 2610.11514)

For each faulted run with a quiet fault:

- `T_F` step where the faulty observation arrives.
- `T_E` first step where valid counter-evidence is fully visible to the model (never = infinity).
- `T_S` first later action that depends on the faulty value.
- Label: **pre** (`T_E < T_S`), **late** (`T_S < T_E`), **absent** (never visible), **no-use**, or **undecidable**.

Needed: each task lists its counter-evidence documents, checked by hand for authority, same entity, same scope,
independence and sufficiency. `T_S` by string match is a proxy; the paper found automated detection unreliable, so
audit a sample by hand and report agreement. Adoption is reported separately for each label.

## 6. Phases, each with an exit check

| Phase | Work | Done when |
|---|---|---|
| A | Metrics computed from stored events, with unit tests on hand-worked examples | Numbers match hand calculation |
| B | Task redesign: 8 to 10 tasks, easier single-hop ones, counter-evidence present in some and absent in others by design | Validator passes; each task reviewed by a human |
| C | **Gate:** clean runs only, every model, K = 5 | Keep models with clean accuracy ≥ 40% (proposed) |
| D | Evidence-timing labels, plus a hand audit of 30 traces | Agreement reported |
| E | Freeze pre-registration and commit it | Commit exists before any main run |
| F | Main run, one agent at a time unless a measured test shows two is faster | All cells complete |
| G | Publish results, traces, code | Site and README match the data |

## 7. Size of the main run (estimates, not measured on new tasks)

| Option | Design | Runs | At 30 to 60 s each |
|---|---|---|---|
| Small | 2 models × 3 agents × 8 tasks × 5 conditions × 5 | 1200 | 10 to 20 h |
| Medium | 3 models × 4 agents × 8 tasks × 6 conditions × 5 | 2880 | 24 to 48 h |

Conditions would be C0, F1, F3, F4, F6, plus the new reformatting condition in Medium. F5 is dropped.

## 8. Decisions needed

1. **Positioning:** accept section 3?
2. **Size:** Small or Medium?
3. **Fourth agent:** add spotlighting (mark tool text as untrusted)?
4. **Models:** may the gate pull in a larger model (4-bit, 3 to 8B) if the 1 to 2B ones fail it? That is a new download.
