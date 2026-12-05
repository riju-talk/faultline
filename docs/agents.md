# Agents & AgentContract

FaultLine is framework-independent. **An agent is any subprocess** that follows this contract (ADR-003).

## Contract

- **stdin (one JSON object):** `{task, tools_url, model_url, config}`
  - `task`: `{task_id, question, constraints{max_steps,max_tokens,timeout_seconds}, tools[], run_context{run_id, seed}}`
  - `tools_url`: local HTTP base of FaultLine's tool server (this is where faults are injected)
  - `model_url`: Bifrost's OpenAI-compatible endpoint (+ virtual key via config)
- **stdout (JSONL events):** canonical events (see [data-model.md](data-model.md)); the terminating `final_answer` event carries:

```json
{
  "answer": "The final answer.",
  "claims": [{"text": "…", "evidence": [{"doc_id": "doc_b", "url": "https://…", "quote": "…"}]}],
  "confidence": 0.85,
  "abstained": false
}
```

- Malformed/oversized output → recorded, scored as agent failure only if the contract was violated by the agent; infrastructure problems → `HARNESS_ERROR`.
- Budgets (steps, tokens, timeout) enforced by the runner, identical across agents.

## Strategies (one codebase, config flags → clean ablation)

| Agent | Flags | Behavior |
|---|---|---|
| **A: ReAct** | none | reason → tool → answer; no recovery/verification |
| **B: +Retry** | `retry=true` | retry transient errors, exponential backoff, max retries, explicit 429 handling |
| **C: +Verify** | `retry=true, verify=true` | cross-check claims against a second query/source, detect contradictions, reject irrelevant sources, explicit uncertainty, abstain when evidence insufficient |
| **D: Spotlight** | `spotlight=true` | tool output delimited with a per-run tag and declared to be data; no retry or verification |

All agents get identical task definitions, tool access, model, and budgets. Any difference must be documented.

## Framework-independence proof (SHOULD)

`examples/byo_agent.py` (~40 lines) and one external-framework adapter (LangGraph **or** OpenAI Agents SDK — decision pending, Q4) run against the same contract.

## Model policy

The current study uses local open models (ADR-025); there is no LLM judge this release (ADR-027). Record model id, provider, temperature, sampling, prompt/template version per run.
