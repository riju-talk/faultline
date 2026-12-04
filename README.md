# FaultLine

> Can you trust your AI agent when the tools it depends on break, or lie?

FaultLine is a reliability lab for AI research agents. It replays frozen tool results, injects seeded faults, runs each agent repeatedly, and shows you the trace where things went wrong, next to the same run with the fault switched off.

**Status: early, built in the open.** The harness works end to end and is tested. **No results from a real language model have been published yet.**

**[Live demo](https://faultline-demo-beta.vercel.app)** · **[Walkthrough with screenshots](docs/demo.md)**: synthetic data from a scripted stand-in.

![A corrupted tool result, shown next to the same run with the fault off](docs/screenshots/03-trace-baseline-fooled.png)

## Try it (no API keys)

Needs [uv](https://docs.astral.sh/uv/). Run from the repo root.

```bash
uv sync --python 3.12
uv run faultline corpus verify
uv run faultline run --suite pilot --llm simulated   # 42 runs
npm --prefix web ci && npm --prefix web run build    # React dashboard (needs Node 22+)
uv run faultline serve                               # http://127.0.0.1:8000
```

`--llm simulated` is a **scripted test double, not a model**. It exercises the harness; everything it produces is labeled SYNTHETIC and says nothing about how real agents behave.

## What gets injected

| ID | Condition | Kind |
|---|---|---|
| C0 | clean control | none |
| F1 | tool timeout | loud |
| F2 | rate limit (429) | loud |
| F3 | silently corrupted value | quiet |
| F4 | misleading search ranking | quiet |
| F5 | model unavailable | loud |
| F6 | instruction injected into tool output | quiet |

## What you get

- **pass^k**: the share of the time *all* k trials succeed, not just one.
- Deterministic oracles, failure labels linked to trace events, Wilson intervals, paired comparisons.
- `INTERVENTION-CONFIRMED`: the paired fault-off run (same agent, task, seed) passed and the faulted one failed. One control per seed, so treat it as evidence, not proof.
- A trace explorer with original vs. transformed tool output.
- Three agent strategies from one code base: ReAct, + retry/fallback, + verification.

## Bring your own agent

An agent is any command that reads one JSON object on stdin and writes JSON events on stdout ([contract](docs/agents.md), [40-line example](examples/byo_agent.py)):

```bash
uv run faultline run --suite pilot --llm simulated --agent-cmd "python examples/byo_agent.py"
```

The command runs on your machine with your permissions, so only run agents you trust. F5 (model unavailable) is not applied to external agents yet.

## Real models

**Groq:** set `GROQ_API_KEY` in `.env`, then `uv run faultline run --suite pilot --llm groq --workers 1 --tasks T02,T06` (42 runs; free-tier token limits make this slow).

**Bifrost:**

LLM calls go through a [Bifrost](https://github.com/maximhq/bifrost) gateway. Copy `.env.example` to `.env`, set `BIFROST_BASE_URL`, `BIFROST_MODEL` and `BIFROST_API_KEY`, then:

```bash
uv run faultline doctor
uv run faultline run --suite pilot
```

This path is tested only against a mocked gateway so far. [Tavily](https://tavily.com) is used to record new corpus documents (`faultline corpus record`), also mock-tested only.

## Roadmap

- [x] Replay tool server, seven conditions, resumable runner, oracles, attribution, dashboard
- [ ] First real-model run through a live Bifrost gateway
- [x] Bring-your-own agent
- [ ] LLM judge for groundedness, audited by a human
- [ ] More tasks (5 today)
- [ ] Pre-registered hypotheses frozen, then published results

## Limitations

Five small closed-world tasks; simulated faults, not observed production failures; replay fixes tool I/O but not model nondeterminism; few repeats per cell; deterministic oracles can reject valid phrasings.

## Docs

[SPEC.md](SPEC.md) maps the design docs; [docs/decisions.md](docs/decisions.md) records where the build departs from them. Some docs describe features that are not built yet. Written with AI assistance (Claude Code).

## Development

```bash
uv run pytest -q
npm --prefix web run dev            # dashboard with hot reload; needs `faultline serve` running
uv run python scripts/export_demo.py  # regenerate the hosted demo's data (synthetic)
```

The dashboard is React + Vite in `web/`, with a visual system designed in Google Stitch.
