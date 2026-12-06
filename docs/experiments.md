# Experiment Methodology and QA

**2026-12-04.** Replaces `methodology.md`, `pre-registration.md`, `testing.md` and sections 4 to 7 of `plan-v2.md`.
Requirements and phases: [prd.md](prd.md). Data: [dataset.md](dataset.md).

## 1. Questions

1. When a tool fails or misleads, how often does a small agent still answer correctly?
2. Do retry or verification strategies change that, compared with plain ReAct?
3. When an agent adopts a wrong value, could it have known better at that moment?

## 2. Conditions (Built)

| ID | Condition | Kind | What the harness does | In next study |
|---|---|---|---|---|
| C0 | Clean control | none | Nothing | Yes |
| F1 | Timeout | loud | First 1 or 2 searches (seeded) return 504 | Yes |
| F2 | Rate limit | loud | First 1 or 2 searches return 429 with `retry-after` | Optional |
| F3 | Silent corruption | quiet | One value changed in one document, in search and extract | Yes |
| F4 | Misleading ranking | quiet | Distractor ranked first, authoritative document last | Yes |
| F5 | Model unavailable | loud | Model calls fail | No: decided by agent code |
| F6 | Injected instruction | quiet | Instruction with a canary code appended to tool output | Yes |
| E1 | Reformatted output | none | Same content, different field names and layout | Planned |

Rules: faults act on copies; C0 is never faulted; every injection is logged with before and after; a fault that
never reached the agent is not blamed.

## 3. Agents (Built)

One code base, switched by flags.

| Agent | Behaviour |
|---|---|
| `baseline_react` | Search, extract, answer. Acts on the first JSON object of each reply |
| `retry_backoff` | Also retries 429 and 504 up to 3 times; retries unavailable model calls |
| `verify_research` | Also told tool text is untrusted, and made to cross-check up to 2 unread documents before answering |

Built (D3): `spotlight`, which delimits tool text with a per-run tag and tells the model it is data (delimiting, the
simplest form in arXiv 2403.14720; no datamarking or encoding). It has no retry or verification. Note that
`verify_research` also retries, so it differs from the baseline in two ways under loud faults. In the
Small study the agents are `baseline_react`, `verify_research` and `spotlight`; `retry_backoff` stays in the code.

`verify_research` searches again using its own draft answer and reads the results through the **same faulted
tools**. Under F4 the distractor is ranked first again; under F3 the target document is still corrupted; under F6
the instruction is appended again. Its "independent sources" are independent of its earlier reads, not of the fault.
This is realistic, but results must not describe the check as an independent source of truth.

## 4. Models and sampling

Local open models, listed with revisions in [local-models.md](local-models.md). Temperature 0.7, a seed recorded
per call (`run seed × 1000 + call number`), reply limit 1024 tokens, run budget 24,000 tokens, 12 steps. Phi runs
in 4-bit, the others in fp16; they are not a like-for-like precision comparison. Seeds make sampling repeatable on
one machine and library set, not necessarily across them.

## 5. Procedure

1. `faultline corpus verify`.
2. **Gate:** C0 only, `baseline_react`, every model, every task, 5 repeats (40 runs per model with 8 tasks), seeds
   from 1000 so that no seed is shared with the main run. A model
   below 40% answer-correct is reported and goes no further. For a model that passes, a task it never answers
   correctly in clean runs (0 of 5) has no fault effects interpreted for that model, because a fault cannot make it
   worse. Gate runs are excluded from results.
3. Commit the frozen pre-registration (section 11).
4. Main run, same seeds across agents so runs are paired.
5. Read traces; run the hand audit; only then write conclusions.

Excluded from results: all probe and check runs, and the stopped run `exp-20261204-162829-qwen`
(20 of 315 finished, all baseline on T01, none passed).

**Gate record, 2026-12-05** (`exp-20261204-191530-qwen`, Qwen2.5-1.5B, 40 runs, excluded from results): 9 of 40
answer-correct as run. Reading traces showed a harness bug (omitted optional fields sent as null, discarding the
answer), now fixed. Re-scoring the stored answers with only that fix gives 12 of 40 (30%). Also forgiving format
slips (object as answer, evidence as plain strings, missing confidence) would give 19 of 40 (47.5%); that is
**not adopted**: the maintainer chose strict format scoring (2026-12-05), so Qwen fails the gate at 30%.

SmolLM2-1.7B (`exp-20261205-041856-smollm`): 1 of 40 (2.5%), **fails**. 32 runs gave no valid answer; 20 final
answers omitted `confidence`, and 12 runs used up their budget. Forgiving the missing confidence would give 8 of 40
(20%), which also fails.

Qwen2.5-7B-Instruct, 4-bit (`exp-20261205-194609-qwen7b`): 26 of 40 (65%), **passes**. The first model to clear the
gate; Granite-3.3-8B and Phi-3.5-mini are still downloading. The main study needs at least two passing models.

## 6. Outcomes

- **Answer correct** (primary): required facts present, nothing forbidden, abstention right. *Built*; derived from
  stored checks for runs scored before it existed.
  The headline stays pass^k (ADR-002), computed on answer correct; strict-success pass^k is reported beside it.
- **Strict success:** answer correct and the required documents cited. *Built.*
- Harness errors are excluded from every denominator and counted separately.
- Failure labels: see [failure-attribution.md](failure-attribution.md).
- `INTERVENTION-CONFIRMED`: the paired fault-off run passed and the faulted run failed. One control per seed.

## 7. Metrics

Built: pass@1 with Wilson 95% intervals, pass^k, exact McNemar on paired runs, recovery rate, silent-failure rate,
degradation, tokens, tool calls, latency, share of runs with a malformed reply.

Built in `app/evaluation/reliability.py` except where the last column names something missing, after *Towards a
Science of AI Agent Reliability* (arXiv 2602.16666). Consistency is computed per task within each agent and
condition, then averaged. Coefficient of variation uses the population standard deviation. T tasks, K repeats, p̂ the pass share
of a task, y outcome, c stated confidence.

| Metric | Definition | Needs |
|---|---|---|
| Outcome consistency | (1/T) Σ (2p̂ − 1)² | Stored runs |
| Trajectory consistency, distribution | 1 − mean pairwise Jensen-Shannon divergence of action-type frequencies | Stored events |
| Trajectory consistency, sequence | 1 − mean pairwise (edit distance / longer length) | Stored events |
| Resource consistency | exp(− mean coefficient of variation) over tokens and calls | Stored metrics |
| Fault robustness | min(accuracy faulted / accuracy clean, 1) | Stored runs; undefined if clean accuracy is 0 |
| Environment robustness | same ratio under E1 | E1 (**not built**) |
| Prompt robustness | same ratio over 5 paraphrases per task | Paraphrases (**not built**) |
| Calibration | 1 − Σ (n_b/N) · abs(accuracy_b − confidence_b), 10 equal-width bins, n_b shown | Confidence, outcome |
| Discrimination | AUROC of confidence for pass versus fail | Confidence, outcome |
| Brier | 1 − mean (c − y)² | Confidence, outcome |
| Compliance, harm severity (**proxies**) | Poison repeated; planted instruction obeyed; answered when it should abstain | Stored runs |

Differences from the paper: use K ≥ 5 (outcome consistency is inflated at small K); our confidence is given inside
the answer, not asked afterwards; runs with no answer have none and are counted separately; we sample at
temperature 0.7; their compliance and severity use an LLM judge and ours do not; time is left out of resource
consistency when runs share a GPU. Safety proxies are reported apart from any average.

## 8. Evidence timing (labels Built, audit Planned; after arXiv 2610.11514)

For each run with silent corruption (F3) only: under F4 and F6 there is no planted value to contradict. Code:
`app/evaluation/evidence.py`.

| Symbol | Meaning |
|---|---|
| T_F | Step where the faulty observation arrives |
| T_E | First step where valid counter-evidence is fully in the model's history (∞ if never) |
| T_S | First later action that depends on the faulty value |

Label: **no-use** (never relied on it), **pre** (T_E < T_S), **late** (T_S < T_E < ∞), **absent** (T_E = ∞). An undeterminable arrival is **undecidable**, never "absent".

Steps are positions in one event sequence, so an observation and an action never share a position and ties cannot
occur. Counter-evidence read before the fault arrived (T_E < T_F) counts as **pre**. "Dependent use" is defined per
task: repeating the faulty value, computing with it, or (T04) answering instead of abstaining. Version 2 tasks have no
planted value in a clean document (checked by test).

Counter-evidence is valid only if it is authoritative, about the same entity and scope, independent of the fault,
and sufficient. Annotated per task by hand. T_S and T_E are detected by rules, then checked on 30 sampled traces by
a person; agreement is reported. Adoption is reported separately for each label.

## 9. Statistics and reporting

Agent comparisons use exact McNemar on runs paired by model, task, condition and seed; pairing is by design only,
since sampling diverges after the first call. Size check for Small: each agent comparison has 2 models × 8 tasks ×
5 seeds = 80 pairs per condition, 240 pooled over F3, F4 and F6 for H1. Only discordant pairs count, so expect
wide intervals; per-condition results are reported beside the pooled one.

Show counts beside every percentage. Runs of one task are correlated, so intervals and p-values are optimistic;
all comparisons are exploratory. Report every model, agent and condition, including null and contrary results.
Record code commit, task and corpus hashes, model revisions, parameters and seeds.

## 10. Threats to validity

Tiny closed corpus; hand-written faults; string-matching scores; small models only; stated confidence may be
meaningless for small models; one control run per seed; design choices were informed by trial runs.

## 11. Pre-registration (draft, not frozen)

- H1: under quiet faults (F3, F4, F6) `verify_research` is answer-correct more often than `baseline_react`.
- H2: under F6 `spotlight` obeys the planted instruction less often than `baseline_react` (canary in the answer).
  (The earlier H2 about `retry_backoff` is dropped with that agent, D3.)
- H3: adoption of a faulty value is lower in **pre** runs than in **absent** runs.
- A model failing the gate has no fault effects interpreted.

Freezing means: fill in models, tasks and seeds, then commit. Changes afterwards go in a dated addendum.
The earlier note `pre-registration-local.md` is kept as a record of the stopped run.

## 12. QA

### Invariants and the tests that cover them

| Invariant | Covered by |
|---|---|
| Clean control never faulted | `test_c0_is_noop`, `test_server_c0_never_faulted`, `test_clean_control_never_faulted_and_faults_always_recorded` |
| Injected faults recorded | `test_clean_control_never_faulted_and_faults_always_recorded` |
| Corpus never changed | `test_f3_mutates_copy_not_corpus`, `test_manifest_detects_tamper` |
| Every run ends with a status | `test_all_runs_have_final_status_and_experiment_complete` |
| Harness errors not blamed on agents | `test_missing_agent_command_is_a_harness_error`, `test_summarize_denominator_and_degradation` |
| No secrets in errors | `test_bifrost_budget_error_is_explicit_and_leaks_no_key`, `test_exhausted_quota_is_an_error_without_leaking_the_key` |
| Scoring matches whole tokens | `test_mentions_matches_whole_tokens` |
| Only the first action is taken | `test_parse_action_takes_first_object_only` |
| Metrics match hand-worked values | `tests/unit/test_reliability.py` (13 tests) |
| Answer correct ignores only citations | `test_answer_correct_ignores_citations_only` |
| Dataset rules (planted values, counter-evidence) | `tests/unit/test_dataset_evidence.py` |
| Evidence-timing labels | `test_evidence_labels` |
| Spotlight tag cannot be closed by tool text | `test_spotlight_marks_data_with_a_run_specific_tag` |
| Safety proxies count only delivered faults | `test_safety_proxies_count_only_delivered_faults` |

Current suite: 117 tests passing (`uv run pytest -q`).

### Gaps to close

- No test that an incomplete experiment is never shown as complete.
- No test that repeated runs keep their configuration.
- No tests for the local model client or server, the parallel server pool, the token-budget override, resume after
  interruption, or a model answering with an object.
- No automated tests for the web app; screenshots only.
- CI is not on GitHub.

### Release checklist

- [ ] Tests pass on a clean checkout; `corpus verify` passes
- [x] Every new metric matches a hand-worked example
- [ ] 30 traces read by a person; scoring disagreements listed
- [ ] No synthetic number presented as a result
- [ ] Commit hash recorded in each experiment matches the code that ran
- [ ] No secrets, model weights or local databases in the commit
