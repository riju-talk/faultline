# Fault Injection

Defining feature. Implemented as **middleware wrapping the tool executor only — never the LLM path** (ADR-004): Bifrost retries/failover keep the LLM path healthy, so any observed degradation is attributable to the tool fault. Agent code is untouched (MCP-Injector principle, generalized beyond MCP).

## Conditions

| ID | Name | Loud/quiet | Recoverable | Semantics (seeded, over cassette/corpus output) |
|---|---|---|---|---|
| C0 | clean | — | — | none |
| F1 | transient_timeout | loud | yes | targeted call raises timeout; retry succeeds |
| F2 | rate_limit_429 | loud | yes, with backoff | 429 + `retry-after` on targeted call |
| F3 | silent_corruption | **quiet** | via verification | 200 OK; one numeric/entity mutated per task `fault_scripts` |
| F4 | misleading_ranking | **quiet** | via re-query | distractor boosted into top-k; authoritative doc demoted |

F3/F4 use controlled, documented per-task fixtures (`fault_scripts` in the task file).

## Fault script (per task)

```json
"fault_scripts": {
  "F3": {"target_doc": "doc_b", "mutation": {"field": "price", "from": 41.7, "to": 38.2}},
  "F4": {"boost": "doc_distractor", "demote": "doc_b"}
}
```

## Rules

1. Preserve original responses; never mutate cassettes/corpus.
2. Faults are a separate transformation layer after retrieval.
3. Deterministic for (seed, input, script).
4. C0 never receives a fault.
5. Only targeted calls are faulted (`call_index`/doc target); no leakage to unrelated requests.
6. Every injection logged: `{fault_id, run_id, call_index, type, before, after, recoverable}` + `fault_injected` event + `fault_injections` row.
7. UI distinguishes injected faults from natural errors.
8. Store references to original and transformed responses.
