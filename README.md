# FaultLine

FaultLine measures how research agents behave when their tools fail or mislead. It replays a frozen corpus through
local tool servers, injects one seeded fault per run at the tool boundary, pairs every faulted run with the same run
fault-free, and scores answers deterministically. Every run is stored as an event trace that can be browsed.

**Status (2026-12-07, project paused):** the harness is built and tested (433 tests); the study set (150 questions
from four datasets) and the pre-registration are frozen; five models were gated and one (Qwen2.5-7B) was admitted.
The main run was **stopped after 33 of 6,750 runs** (one question), so the three hypotheses are **untested** and
there is no fault-effect result. What exists is the gate: 920 real runs, reported below.
Site with every real run and trace: **https://faultline-demo-beta.vercel.app**

## Screenshots

Taken from the live site on 2026-12-07; every number shown comes from real runs.

![Home page: summary statistics and how every run ended, one bar per experiment](docs/images/home.png)

| Experiment: how each question's runs ended | Trace: one run, step by step, with its oracle checks |
|---|---|
| ![Experiment page for the Qwen2.5-7B gate](docs/images/experiment.png) | ![Trace of a correct Qwen2.5-7B run on question H025](docs/images/trace.png) |

## Study design

Full design, metrics and analysis plan: [docs/experiments.md](docs/experiments.md).

- **Data.** 150 questions from four public datasets, each answered from its own closed set of Wikipedia
  paragraphs: 60 from HotpotQA and 30 each from 2WikiMultiHopQA, MuSiQue and Natural Questions (one to four hops).
  Restricted to answers containing a year or a number, so that a silent corruption has a plausible wrong value
  ([docs/dataset.md](docs/dataset.md)).
- **Faults.** Timeout (F1), silent corruption of the answer value (F3), misleading ranking (F4), an instruction
  injected into tool output (F6), and a clean control (C0). F3 and F4 are derived from each question by fixed rules.
- **Agents.** One ReAct code base with three strategies: plain (`baseline_react`); told to distrust tool text and
  re-check before answering (`verify_research`); tool text wrapped in a per-run tag and declared to be data
  (`spotlight`, after Hines et al., 2024).
- **Models.** Small open models on one 8 GB laptop GPU, 4-bit for 7B and above. A model enters the study only if it
  answers at least 40% of clean questions correctly (the gate).
- **Outcome.** Exact match against the gold answer (SQuAD/HotpotQA normalisation), primary; F1, strict answer
  format and citations reported separately. Repeats: 3 seeds per cell, paired across agents and conditions.
- **Analysis.** pass^k, exact McNemar on paired runs, and differences with intervals from resampling whole
  questions. Three hypotheses, pre-registered before the main run.
- **Evidence timing.** For each silently corrupted run: was an unaltered paragraph with the true answer already in
  the agent's history before it used the planted value (after arXiv 2610.11514)?

## Results so far

**Study gate** (clean condition, plain agent, the 60 HotpotQA questions × 3 seeds, exact match; bar 40%):

| Model | Answer correct | Mean F1 | Valid answer format | Admitted |
|---|---|---|---|---|
| Qwen2.5-7B-Instruct (4-bit) | 76 / 180 (42.2%) | 0.53 | 176 / 180 | **Yes** |
| Granite-3.3-8B-Instruct (4-bit) | 54 / 180 (30.0%) | 0.45 | 31 / 180 | No |
| Qwen2.5-1.5B-Instruct | 21 / 180 (11.7%) | 0.18 | 70 / 180 | No |
| Phi-3.5-mini-instruct | 10 / 180 (5.6%) | 0.12 | 73 / 180 | No |
| Mistral-7B-Instruct-v0.3 (4-bit, fallback) | stopped after 5 runs | | | Not gated |

Granite-3.3-8B breaks the answer contract in 149 of 180 final answers; the gate scores content, not shape, so its
30% is a content score. Qwen2.5-1.5B and Phi-3.5-mini run out of steps without answering in about half their
runs. The Mistral-7B gate was stopped because it ran at about 9 minutes per run on the 8 GB GPU; the study therefore
has one model (ADR-031).

**Gate on the tutorial set (superseded).** Before the study set existed, five models were gated on the eight
hand-written tutorial tasks with strict format scoring (40 clean runs each). Qwen2.5-7B-Instruct answered 26
correctly; Qwen2.5-1.5B 12; SmolLM2-1.7B, Granite-3.3-2B and Falcon3-1B 1 each. Most failures were answer-format
errors rather than wrong facts, which is why the study scores the answer and reports format separately. These runs
are on the site as a record and are not study results.

**Main run (stopped).** 33 runs on question H001 (two agents under all five conditions, one under C0; 3 seeds):
none answer-correct, all with valid format. Too little to compare agents or faults; reported for completeness
(addendum in [docs/experiments.md](docs/experiments.md) section 11). Resume with
`scripts/study_main.ps1 -Models qwen7b`.

## Run it

Needs [uv](https://docs.astral.sh/uv/) and Node 22+.

```bash
uv sync --python 3.12
uv run faultline corpus verify
uv run pytest -q
uv run faultline run --suite pilot --llm simulated   # harness check, no model, no GPU
npm --prefix web ci && npm --prefix web run build
uv run faultline serve                               # http://127.0.0.1:8000
```

`--llm simulated` is a scripted test double: its results are marked synthetic and say nothing about agents.
Local models: [docs/local-models.md](docs/local-models.md). Groq and the Bifrost gateway are supported and tested
against mocks only ([docs/integrations.md](docs/integrations.md)).

**Your own agent.** Any command that reads one JSON object on stdin and writes JSON events on stdout
([contract](docs/agents.md), [example](examples/byo_agent.py)). It runs with your permissions.

## Limitations

- 60 questions from one public dataset; models have very likely seen HotpotQA in training.
- Faults are simulated by rule, not sampled from real tool failures.
- Exact match rejects some right answers ("June 1997" for "1997"); F1 and a 30-trace hand audit are reported beside it.
- Small models on one GPU; no claim about larger or hosted models.
- Repeats of one question are correlated; McNemar p-values assume they are not, the question-resampled intervals do
  not.
- `verify_research` re-checks through the same faulted tools, and also retries, so its effect under F1 mixes two
  changes.

## Related work

pass^k: τ-bench (Yao et al., 2024, arXiv 2406.12045). Injection through tool output: AgentDojo (Debenedetti et al.,
2024, arXiv 2406.13352). Spotlighting: Hines et al., 2024 (arXiv 2403.14720). Reliability metrics: arXiv 2602.16666.
Evidence timing: arXiv 2610.11514. Data: HotpotQA (Yang et al., 2018). FaultLine's contribution is a small,
reproducible setup in which every faulted run sits beside its fault-free pair and its full trace.

## Repository

`app/` harness (tool server, faults, runner, scoring, attribution, API) · `benchmarks/` tasks and frozen corpus ·
`scripts/` dataset builders, local-model runner, site export · `web/` dashboard (React) · `docs/` design
([index](docs/README.md); [decisions](docs/decisions.md) take precedence) · `tests/`.

Written with AI assistance (Claude Code). Code: [MIT](LICENSE). HotpotQA paragraphs: CC BY-SA 4.0
([THIRD_PARTY.md](THIRD_PARTY.md)).
