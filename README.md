# FaultLine

> Can you trust your AI agent when the tools it depends on break, or lie?

FaultLine is a reliability-testing harness for AI research agents. It replays frozen tool results, injects one seeded fault at a time, repeats each run, and shows the trace next to the same run with the fault switched off.

**Status: an early harness, not a benchmark result.** The pipeline works end to end and is tested. **No study on a real language model has been completed or published.** Everything in the live demo comes from a scripted stand-in. The first real-model step, a clean-run gate, is in progress: the first model tried (Qwen2.5-1.5B) answered 30% of clean runs correctly, below the 40% bar set for measuring fault effects ([record](docs/experiments.md)).

**[Live demo](https://faultline-demo-beta.vercel.app)** (synthetic data)

![A corrupted tool result, shown next to the same run with the fault off](docs/screenshots/03-trace-baseline-fooled.png)

## What it does

| ID | Condition | Kind |
|---|---|---|
| C0 | clean control | none |
| F1 | tool timeout | loud |
| F2 | rate limit (429) | loud |
| F3 | silently corrupted value | quiet |
| F4 | misleading search ranking | quiet |
| F5 | model unavailable | loud |
| F6 | instruction injected into tool output | quiet |

- **Replay:** tools answer from a frozen, checksummed corpus, so a fault is the only thing that differs on the tool side.
- **Paired control:** `INTERVENTION-CONFIRMED` means the fault-off run (same agent, task, seed) passed and the faulted one failed. One control per seed: evidence, not proof.
- **Repeated runs:** reports pass^k (all of k trials succeed), Wilson intervals and paired comparisons.
- **Failure labels** linked to the trace events behind them, with original and transformed tool output side by side.
- **Four agent strategies** from one code base: ReAct, + retry/fallback, + verification, + spotlighting (tool output marked as data).
- **Reliability metrics:** outcome, trajectory and resource consistency, fault robustness, calibration and safety proxies, with definitions in [docs/experiments.md](docs/experiments.md).
- **Evidence timing** for silent corruption: could the agent have seen contradicting evidence before it relied on the wrong value? Labels come from string matching and have not been audited by hand.

## Try it (no API keys, no GPU)

Needs [uv](https://docs.astral.sh/uv/) and Node 22+. Run from the repo root.

```bash
uv sync --python 3.12
uv run faultline corpus verify
uv run faultline run --suite pilot --llm simulated   # 56 runs
npm --prefix web ci && npm --prefix web run build
uv run faultline serve                               # http://127.0.0.1:8000
```

`--llm simulated` is a **scripted test double, not a model**. Its behaviour under each fault is written into the script, so differences between agents in synthetic results are built in. They show that the harness records and scores correctly, and nothing about real agents.

## Bring your own agent

An agent is any command that reads one JSON object on stdin and writes JSON events on stdout ([contract](docs/agents.md), [example](examples/byo_agent.py)):

```bash
uv run faultline run --suite pilot --llm simulated --agent-cmd "python examples/byo_agent.py"
```

The command runs on your machine with your permissions, so only run agents you trust. F5 is not applied to external agents.

## Real models

| Path | How | State |
|---|---|---|
| Small open models on your GPU | [docs/local-models.md](docs/local-models.md) | Runs on an 8 GB laptop GPU; no completed study yet |
| Groq | set `GROQ_API_KEY` in `.env`, then `--llm groq --workers 1` | Tested against a mock only |
| [Bifrost](https://github.com/maximhq/bifrost) gateway | set `BIFROST_*` in `.env`, then `faultline doctor` | Tested against a mock only |

[Tavily](https://tavily.com) records new corpus documents (`faultline corpus record`), also mock-tested only.

## Limitations

Read these before citing anything.

- **Tiny benchmark:** eight closed-world tasks over short documents, seven of them fictional, written with AI assistance and not yet reviewed by a person ([dataset](docs/dataset.md)).
- **Simulated faults,** hand-written per task, not sampled from production failures.
- **String-matching scoring:** it can reject a valid phrasing, and recognises only a few ways of naming a wrong value in order to reject it.
- **Strict answer format:** a correct value in a malformed answer counts as wrong.
- **Not independent samples:** repeats of one task are correlated, so intervals and p-values are optimistic.
- **F5 is mostly by design:** the result depends on whether the agent has a fallback.
- Replay fixes tool input and output, not model sampling.

## Related work

FaultLine combines ideas others established. pass^k comes from [τ-bench](https://arxiv.org/abs/2406.12045). Prompt injection through tool output is studied far more thoroughly by [AgentDojo](https://arxiv.org/abs/2406.13352). The fault-injection approach follows chaos engineering. What this project adds is a small, inspectable harness that puts a faulted run beside its paired control.

## Roadmap

- [x] Replay tool server, seven conditions, resumable runner, scoring, attribution, dashboard
- [x] Reliability metrics, evidence-timing labels, spotlighting agent, eight tasks
- [x] Bring-your-own agent
- [ ] Pre-registered hypotheses, frozen before the first study
- [ ] First published real-model results
- [ ] Tasks and scoring reviewed by a person
- [ ] Reliability metrics shown in the dashboard
- [ ] CI on GitHub

## Development

```bash
uv run pytest -q
npm --prefix web run dev              # hot reload; needs `faultline serve` running
uv run python scripts/export_demo.py  # regenerate the demo data (synthetic)
```

[SPEC.md](SPEC.md) maps the design documents and [docs/decisions.md](docs/decisions.md) records where the build departs from them. Some documents describe features that are not built. The dashboard is React + Vite in `web/`, with a visual design from Google Stitch. Written with AI assistance (Claude Code). [MIT license](LICENSE).
