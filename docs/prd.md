# Product Requirements Document (PRD)

**Product:** FaultLine · **Version:** 2.0 (reconciles SPEC v1 + Research & Build Plan v2) · **Owner:** solo builder + Claude Code

## 1. One-liner

*Benchmark the agent, not the model.* FaultLine is a framework-independent reliability laboratory: run any research agent against frozen tasks under seeded tool faults, and get **pass^k under stress, cost-per-success, and intervention-confirmed failure diagnoses**.

## 2. Problem & differentiation

Agents look great on clean runs ("90% success") but fail when tools time out, rate-limit, rank badly, or return plausible-wrong data. FaultLine's focus: **seeded, repeated, counterfactual fault experiments**, with attribution checked against a paired run where the fault is off.

## 3. Users & jobs-to-be-done

| Persona | Job |
|---|---|
| Agent developer | "Show me where my agent breaks when tools break, and why." |
| Evaluation researcher | "Give me reproducible, paired, uncertainty-aware comparisons." |
| Skeptical reader | "Let me verify claims offline in one command and see a convincing trace." |

## 4. Goals / non-goals

**Goals (ranked):** (1) trustworthy, reproducible experiment; (2) the trace explorer with counterfactual diff (hero); (3) clear multi-metric comparison; (4) genuine Bifrost + Tavily integration; (5) framework independence demonstrated.
**Non-goals:** see [product.md](product.md). Also: no composite score, no model leaderboard, no auth, no Postgres/Celery/Redis, no second frontend stack.

## 5. Requirements — ranked (MoSCoW)

Priority reasoning: the demo story is *clean vs poisoned replay → counterfactual diff → heatmap → one-command reproduction*. Anything not serving that story or the integrity of the numbers is demoted.

### MUST (ship-blocking)

| ID | Requirement | Source |
|---|---|---|
| M1 | Frozen task registry T01–T08 with deterministic oracles + per-task fault scripts, corpus committed to repo | spec §9, plan §3.1 |
| M2 | AgentContract: agent = subprocess; JSONL events on stdout; tools via local HTTP; model via Bifrost OpenAI-compatible endpoint | plan §4 |
| M3 | Three agent strategies from one codebase via config flags (ReAct / +retry / +verify) | plan §5 |
| M4 | Content-addressed cassettes; replay default; offline, no keys | spec §7, plan §4 |
| M5 | Seeded fault middleware wrapping the **tool executor only**; C0, F1–F4; injection log; originals untouched | spec §8, plan §3.2 |
| M6 | Canonical event stream persisted to SQLite; per-run checkpoint/resume | spec §13, plan §4 |
| M7 | Deterministic oracle scoring; harness errors excluded from denominators | spec §11, §18 |
| M8 | Metrics: success, pass@1, **pass^k**, Wilson/bootstrap CIs, cost-per-success, silent-failure, recovery, degradation | plan §3.3 |
| M9 | Attribution decision tree with evidence links + **counterfactual re-run → INTERVENTION-CONFIRMED** | plan §3.4 |
| M10 | Bifrost carries *all* LLM traffic (agents + judge), VKs with budgets, metadata for correlation | plan §4 |
| M11 | Tavily genuinely used (recording phase + live mode behind adapter) | spec §5.3 |
| M12 | Trace explorer with injection markers + counterfactual diff | spec §16 |
| M13 | Compare page (heatmap agent × condition, pass^k, cost-per-success, paired deltas) | plan §6 |
| M14 | `faultline run --suite full --replay --seed 42` reproduces numbers offline | plan §5 |
| M15 | Pre-registration frozen before the main grid; results report all conditions | plan §3.5 |
| M16 | README with methodology + limitations; no fabricated/unmarked-synthetic data | spec §22 |

### SHOULD

| ID | Requirement |
|---|---|
| S1 | Claude judge (temp 0, pinned model, bounded evidence packet, archived) for groundedness; 10% human audit + agreement rate |
| S2 | One external-framework adapter (LangGraph or OpenAI Agents SDK) + 40-line `byo_agent.py` |
| S3 | McNemar paired agent comparison |
| S4 | `/report` page + JSON export |
| S5 | `faultline doctor`, `tasks validate`, `cassettes verify` |
| S6 | Pinned price catalog via Bifrost custom pricing |

### COULD

OTel export from Bifrost · Bifrost dashboard side-by-side shot · retry-efficiency chart · dark-mode polish · TRAIL category mapping column.

### WON'T (this release)

Distributed scheduler · user accounts · PostgreSQL · arbitrary user-supplied agent sandboxing beyond subprocess + timeout · ML-based diagnosis · composite scores.

## 6. Success metrics 

- Smoke grid (60 runs) passes; full grid (600 runs) completes with checkpoint/resume.
- Replay of the full suite is bit-identical in **tool inputs/outputs**; remaining LLM nondeterminism documented.
- ≥10% judge verdicts human-audited, agreement reported.
- A reader can run one command, offline, and see the same tables.
- Demo shows at least one `TOOL_TRUST_FAILURE, INTERVENTION-CONFIRMED` trace from real stored data.

## 7. Constraints & assumptions

- Solo builder, ~3 working days; Claude Code quota is limited → spec-first, large coherent scaffolds, small phase gates.
- Budget cap $30 (agents ≈ $3–8, judge ≈ $10–20, Tavily ≈ 200–400 credits) — enforced by VK budgets + provider console.
- Agents run on a non-Claude model (Gemini Flash-class) because the judge is Claude (self-preference bias ◇).
- Bifrost/Tavily API details unverified until [integrations.md](integrations.md) is filled in.

## 8. Risks

See [open-questions.md](open-questions.md) (risk register).

## 9. Out-of-scope honesty

Simulated faults ≠ real-world faults; n=5 seeds is small; closed-world corpus ≠ open web; LLM nondeterminism persists under tool replay. All stated in README/report.
