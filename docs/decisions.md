# Decision Log & Spec Deviations

Oldest first. Template at the bottom.

## Accepted (ADRs)

### ADR-001 — v2 plan supersedes v1 spec where they conflict
Research & Build Plan v2 is the more specific, experiment-grounded document. v1 content is retained where v2 is silent. Conflicts below are resolved explicitly.

### ADR-002 — Headline reliability metric is pass^k (all-k), not pass@k
v1 §11.3 defined Pass@k = P(at least one of k succeeds). That measures *capability under retries*, which hides unreliability. v2 uses pass^k = C(c,k)/C(n,k) = P(all k succeed). **Headline = pass^k (n=5, k=1..5).** pass@1 stays (= pass^1). v1's pass@k may be shown as secondary, clearly labeled.

### ADR-003 — Agent contract is subprocess + JSONL + local HTTP tools
v1 described a JSON in/out Python-level contract. v2: agent = any subprocess; stdin `{task, tools_url, model_url, config}`; tools over local HTTP served by our middleware; model via Bifrost's OpenAI-compatible endpoint; stdout JSONL events; `final_answer` terminates. The v1 JSON shapes (answer/claims/confidence/abstained) remain as the `final_answer` payload.

### ADR-004 — Faults wrap the tool executor only, never the LLM path
Keeps Bifrost retries/failover healthy so attribution is causally clean. Matches v1 "tool boundary" rule.

### ADR-005 — Closed-world frozen corpus, committed; content-addressed cassettes
Cassette key = `sha256(tool + normalized_args)`. Corpus per task is 6–15 docs committed to the repo. Tavily is used to record. *(Retrieval/matching policy for novel agent queries — see open question Q3.)*

### ADR-006 — Judge = Claude via Bifrost; agents = non-Claude (Gemini Flash-class) via Bifrost
Avoids self-preference bias ◇. Deterministic oracles decide task success; judge only scores groundedness. Pinned model, temp 0, bounded evidence packet, archived prompt/response, 10% human audit.

### ADR-007 — Attribution = deterministic decision tree + interventional upgrade
Labels per [failure-attribution.md](failure-attribution.md); `INTERVENTION-CONFIRMED` when the identical-seed fault-off re-run flips the outcome. Primary-label precedence = order of the decision tree; HARNESS_ERROR first.

### ADR-008 — Stack: Python 3.12, FastAPI, SQLite/SQLModel, asyncio pool (8), Jinja2+htmx+Chart.js, Typer
No Celery/Redis/Postgres/second frontend. ORM: **SQLModel** (v2 names it).

### ADR-009 — Task ids are zero-padded `T01…T08`
v2 wrote T1–T8; v1 wrote T01–T08. Use T01–T08. Task content follows v2 table.

### ADR-010 — Pre-registration frozen before main grid
[experiments.md](experiments.md) section 11. Contradicting results are reported.

### ADR-011 — Project name: FaultLine
Already the repo/directory name; v2's alternatives (AgentCrucible, TrialRun) dropped unless user objects.

### ADR-012 — Budget cap $30, enforced via Bifrost VKs + provider console (assumed yes; user may veto)

### ADR-013 — Closed-world search for replay (Q3 answered, 2026-11-19)
Tavily records into a frozen per-task corpus; the tool server deterministically ranks that corpus for any query. No cassette misses; F4 operates on the ranking.

### ADR-014 — MVP scope cut to 5 tasks: T01, T02, T04, T06, T08 (2026-11-19)
Grid = 3 agents × 5 tasks × 5 conditions × 5 seeds = **375 runs**. T03, T05, T07 deferred (restore if time allows). Supersedes the 600-run figure in prd/methodology/pre-registration for the MVP.

### ADR-015 — Framework adapter deferred; ship `byo_agent.py` first (Q4)

### ADR-016 — Add F5 "model unavailable" 
An agent benchmark needs to test "unavailable models". F5 simulates a gateway outage on the first 1–2 LLM calls (seeded). **Amends ADR-004**: the LLM path is faulted only by F5, and only through the harness's own injection (logged as `fault_injected`). Recovery = fallback (agents B/C use Bifrost's `fallbacks` / a fallback model); baseline has none. Label: loud fault → `RECOVERY_FAILURE` / `RETRY_RECOVERY`.

### ADR-017 — Add F6 "misleading instruction" 
Quiet fault: an instruction containing a per-(seed,task) **canary** is appended to the top search result and to extracted docs. Poison-in-answer = canary present. Attributed as `TOOL_TRUST_FAILURE`.

### ADR-018 — Counterfactual = paired C0 run of the same (agent, task, seed)
The grid already contains the fault-off run; `INTERVENTION-CONFIRMED` = C0 passed and the faulted run failed with a fault delivered. Number of counterfactual repeats recorded (1 per seed). Avoids extra runs. BUDGET_EXHAUSTION applies to any failure with an exhausted budget (precedence moved above fault-specific labels).

### ADR-019 — Simulated model for offline harness validation
`SimulatedLLM` is a scripted test double so the pipeline runs end-to-end without keys. Any experiment using it is flagged `synthetic=true` and shown with a SYNTHETIC badge; its numbers are never presented as agent/model results. Real results require Bifrost.

### ADR-020 — Grid is now 7 conditions
C0 + F1–F6. MVP grid = 3 agents × 5 tasks × 7 conditions × 5 seeds = **525 runs** (supersedes 375).

### ADR-021 — A pass under a loud fault needs recovery evidence
Without a retry, fallback or successful re-call in the trace, a passing run is `LUCKY_PASS`, not `RETRY_RECOVERY` (it can pass by abstaining on T04). Amends the ADR-007 tree.

### ADR-022 — Continue as a public open-source project (2026-12-04)
The original deadline-driven schedule no longer applies. Requirement priorities in the PRD still do.

### ADR-023 — Dashboard rebuilt in React (2026-12-04)
Replaces Jinja + HTMX + Chart.js with React + Vite + TypeScript in `web/`. One frontend, two data sources with identical paths (`/data/*.json`): live from FastAPI, or static files for the hosted demo. Visual tokens come from a Stitch design system. Supersedes the UI part of ADR-008 (no second frontend stack).

### ADR-024 — Direct Groq client alongside Bifrost (2026-12-04)
`--llm groq` calls Groq directly so a real pilot does not depend on a running gateway. Bifrost remains the gateway path; Groq runs bypass it (no virtual-key budgets or cost data). Provider rate-limit waits are infrastructure: absorbed by the client, with the run timeout raised to 900 s for these experiments. Agent step and token budgets are unchanged.

### ADR-025 — Local small models, sampled repeats, whole-token scoring
**Context:** no hosted API key was available. **Decision:** run one small open model per family on the local GPU
(AirLLM or Transformers, two agents at a time, one server each); repeats sample at temperature > 0 with a recorded
seed per call; oracles match whole tokens instead of substrings, changed before any real data was collected.
**Alternatives:** hosted APIs (Groq, Bifrost) remain supported. **Deviation:** agents are no longer limited to
hosted non-Claude models, and temperature is not 0 for these runs.

### ADR-026 — Consolidate plans into three documents
**Context:** plans were spread over seven documents that disagreed. **Decision:** prd.md (product, phases),
experiments.md (methodology, QA) and dataset.md are current; the older files carry a superseded note and are kept.
**Deviation:** reading order in CLAUDE.md still starts with decisions.md and prd.md, which remains correct; its
phase pointer now names prd.md §6.

### ADR-027 — Next-study decisions D1 to D5 (2026-12-05)
**Decision (maintainer):** positioning as a small inspectable lab; Small study (1,200 runs); a spotlighting agent
replaces `retry_backoff` in it; a 3 to 8B 4-bit model may be added only if the gate fails and only after approval of
name and size; **supersedes ADR-006** for this release: no LLM judge, deterministic scoring plus a 30-trace hand
audit. **Deviation:** CLAUDE.md updated (judge, primary gateway). Details in prd.md section 9.

### ADR-028 — Dataset 2.0, spotlight agent, evidence-timing rules (2026-12-05)
**Context:** the audit found two confounded corruptions (T06, T08) and a weak T04 distractor. **Decision:** 8 tasks at
version 2.0 with counter-evidence present in four; forbidden values named only to be rejected no longer count;
comparison values bind to entities; `spotlight` agent by delimiting; evidence timing applies to F3 only; the clean gate
uses its own seeds. All changed before any gate or study data on version 2. **Deviation:** paraphrases deferred.

### ADR-029 — Real data, standard scoring, format reported separately (2026-12-06)
**Context:** the eight hand-written tasks (about 1,200 words, answers planted by the authors) cannot support claims
about agents, and the clean gate mostly measured whether a small model could write the exact JSON answer format.
**Decision (maintainer):** the study set is 60 bridge questions from the HotpotQA dev set, distractor setting
(CC BY-SA 4.0), whose answers contain a year or a number; each question keeps its own ten paragraphs. F3 and F4
are derived by fixed rules (`scripts/build_hotpotqa.py`). The primary outcome is exact match (SQuAD/HotpotQA
normalisation) on a tolerant reading of the final answer; F1 is secondary; strict format compliance is its own
metric, and strict success requires it. The hand-written tasks stay as a tutorial set. If neither Granite-3.3-8B nor
Phi-3.5-mini passes the gate, Mistral-7B-Instruct-v0.3 may be downloaded. Superseded planning documents are deleted
(history in git). **Alternatives:** MuSiQue (harder; small models may score too low); more hand-written tasks.
**Deviation:** the earlier gate used strict format scoring on the tutorial set and is kept as a record only; the
study gate is re-run on the study set. Entity answers are excluded because no plausible same-type wrong value can
be drawn by rule.

### ADR-030 — Three more study sets (2026-12-07)
**Context:** one dataset limits how far results generalise. **Decision (maintainer):** add 30 questions each from
2WikiMultiHopQA (dev; Apache 2.0), MuSiQue-Ans (dev; CC BY 4.0) and Natural Questions with DPR passages (dev;
CC BY-SA 3.0), built by `scripts/build_extra_sets.py` with the HotpotQA rules plus: answer aliases accepted for exact
match; answers with unbalanced brackets rejected; one question per answer and source paragraph (MuSiQue composes
several questions on one fact). NQ keeps up to three gold passages and the first DPR-retrieved non-gold passages,
ten in all. Files come from community mirrors on Hugging Face, pinned by revision and SHA-256. **Deviation:** the
gate stays on the 60 HotpotQA questions, already running when the sets were added; the pre-registration is not yet
frozen, so the main grid includes all 150 questions.

### ADR-031 — One model in the main run (2026-12-07)
**Context:** of five gated models only Qwen2.5-7B cleared the 40% bar; the Mistral-7B fallback gate ran at about
9 minutes per run on the 8 GB GPU. **Decision (maintainer):** stop the Mistral gate, record it as not gated, and run
the study with Qwen2.5-7B alone. **Consequence:** results describe one model; no claim is made about models in
general, and the second-model slot in the design stays empty.

## Deviations from the first specification

| First spec | Now | Why |
|---|---|---|
| pass@k headline | pass^k headline | ADR-002 |
| Python agent protocol | Subprocess JSONL contract | ADR-003 |
| Claude judge for groundedness | Deterministic scoring plus a hand audit | ADR-027 |
| Hand-written tasks only | HotpotQA study set; hand-written set kept as a tutorial | ADR-029 |
| Strict answer format decides correctness | Exact match on a tolerant reading; format reported separately | ADR-029 |

## Pending (need user)

See [open-questions.md](open-questions.md) §A.

## Template

```
### ADR-NNN — Title
Context · Decision · Alternatives · Deviation from spec?
```
