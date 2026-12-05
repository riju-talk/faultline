# Product Requirements and Phases

**Version 3.0, 2026-12-04.** Replaces PRD 2.0 (in git history), `roadmap.md` and `plan-v2.md`.
Companions: [experiments.md](experiments.md) (methodology and QA), [dataset.md](dataset.md).
Status words used throughout: **Built** (in the code and tested), **Partial**, **Planned**.

## 1. Product

> A small, inspectable lab for small local agents: paired fault-off controls, every trace browsable, and for each
> fault, whether the evidence to catch it was visible **before** the agent relied on it.

FaultLine is an early open-source harness. It is not a new benchmark and makes no claim about frontier models.

**Problem.** An agent that works on clean tool output can fail quietly when a tool times out or returns a plausible
wrong value. A single success rate does not show where or why.

**Prior work.** Tool-fault testing is an active area (for example arXiv 2606.05806, 2610.11514, 2611.20711,
2611.28341); pass^k comes from τ-bench (2406.12045); injection through tool output is covered by AgentDojo
(2406.13352). FaultLine's contribution is a small, reproducible, browsable setup.

## 2. Users

| Who | Needs |
|---|---|
| Agent developer | See where their own agent breaks, and the trace that shows it |
| Agent or safety researcher | Reproducible paired runs, stated limits, raw traces |
| Skeptical reader | Check a claim against the stored trace without running anything |

## 3. Goals and non-goals

Goals, in order: (1) numbers that can be trusted; (2) a trace view that explains a failure; (3) reliability metrics
in vocabulary others use; (4) bring-your-own agent.

Non-goals: model leaderboard, single composite score, claims about production failures, user accounts, distributed
scheduling, agent sandboxing beyond a subprocess with a timeout.

## 4. Requirements

| ID | Requirement | Priority | Status |
|---|---|---|---|
| R1 | Frozen, checksummed corpus and task definitions | Must | Built (8 tasks, version 2.0) |
| R2 | Seeded fault injection at the tool boundary; originals kept | Must | Built |
| R3 | Agents as subprocesses over a JSON contract; bring-your-own | Must | Built |
| R4 | Event stream per run, resumable experiments | Must | Built |
| R5 | Deterministic scoring; harness errors excluded from rates | Must | Built |
| R6 | pass^k, Wilson intervals, paired McNemar, failure labels | Must | Built |
| R7 | Paired fault-off control per faulted run | Must | Built (one control per seed) |
| R8 | Dashboard: overview, experiment, trace diff, model comparison | Must | Built; comparison page never populated with real data |
| R9 | Real model results | Must | Partial: local pipeline runs, no completed study |
| R10 | Reliability metrics (consistency, robustness, predictability, safety proxies) | Must | Partial: built in `app/evaluation/reliability.py`; environment and prompt robustness wait for E1 and paraphrases |
| R11 | Evidence-timing labels (pre, late, absent) with a hand audit | Must | Partial: labels built; hand audit not done |
| R12 | Pre-registration frozen and committed before the main run | Must | Planned |
| R13 | "Answer correct" reported beside strict success | Must | Built |
| R14 | CI on GitHub | Should | Written, not pushed (token lacks `workflow` scope) |
| R15 | Spotlighting agent (marks tool text untrusted) | Must (D3) | Built |
| R16 | Publish as an Inspect eval | Could | Planned |
| R17 | LLM judge | Won't (this release) | ADR-006 superseded by ADR-027 (D5) |

## 5. What "done" means for the next release

1. A committed pre-registration that predates every main-run result.
2. At least two models that passed the clean gate, all cells complete.
3. Metrics, evidence-timing labels and audit agreement published with traces.
4. README, site and data agree; synthetic data stays labelled.

## 6. Phases

Each phase ends with tests, a short report, and a stop for review.

| Phase | Work | Exit criteria | State |
|---|---|---|---|
| 0 Harness | Replay, faults, agents, scoring, dashboard, local models | Tests pass | **Done** |
| A Metrics | Compute the reliability metrics from stored runs and events | Unit tests match hand-worked values | **Done, awaiting review** |
| B Dataset | 8 to 10 tasks, easier single-hop ones, counter-evidence present or absent by design | Validator passes; each task reviewed by a person | Built; **human review pending** |
| C Gate | Clean runs only, every model, 5 repeats | Keep models with clean answer-correct rate ≥ 40% | Running (Qwen); other models need download approval |
| D Evidence timing | Annotate counter-evidence; label runs; audit 30 traces by hand | Agreement reported | Annotation and labels built; audit needs main-run traces |
| E Freeze | Pre-registration committed | Commit exists before main run | Planned |
| F Main run | Full grid, one agent at a time unless two is measured faster. Small with 8 tasks: 1,200 runs, about 10 to 20 h at the 30 to 60 s per run seen in trials (old tasks; re-measure at the gate) | All cells complete or reported missing | Planned |
| G Publish | Results, traces, site, README | Section 5 met | Planned |

## 7. Constraints

One maintainer; an RTX 5050 laptop GPU with 8 GB; no paid API assumed. Run time is the binding limit.

## 8. Risks

| Risk | Response |
|---|---|
| Small models fail clean tasks, so fault effects cannot be measured | Gate (phase C); a larger quantised model is decision D4 |
| String scoring misjudges answers | Hand audit; report disagreements |
| Evidence timing detected by string match is unreliable | Audit a sample; report undecidable cases |
| Long runs interrupted | Resumable; experiment id recorded before the run starts |
| Work is not novel | Say so; position as a small inspectable lab |

## 9. Decisions (made by the maintainer, 2026-12-05; ADR-027)

| ID | Question | Decision |
|---|---|---|
| D1 | Accept the positioning in section 1? | Accepted |
| D2 | Study size: Small (1,200 runs) or Medium (2,880)? | Small |
| D3 | Add a spotlighting agent? | Yes; it replaces `retry_backoff` in Small |
| D4 | May the gate pull in a 3 to 8B model in 4-bit? (new download) | Yes, only if the gate fails, after the maintainer approves the model name and size |
| D5 | Supersede ADR-006 (Claude judge) and "Bifrost primary" for this release? | Yes: deterministic scoring plus a 30-trace hand audit; the judge stays a later option |
