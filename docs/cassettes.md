# Tool Cassettes, Corpus & Deterministic Replay

Live services change; identical tool outputs are required for fair comparison.

## Corpus (ADR-005)

Each task has a **frozen closed-world corpus** of 6–15 text docs (≈60–80 docs, ~1–2 MB total), saved by hand or via Tavily `search`/`extract` during a recording pass, **committed to the repo** so anyone can replay offline. T06/T07 use official Bifrost/Tavily docs; record the snapshot date/version.

## Cassette

Key: `sha256(tool + normalized_args)` → `response.json`. Immutable; checksummed.

```json
{
  "cassette_id": "T01-0001", "tool": "research_search",
  "request": {"query": "…"}, "response": {"results": [{"title": "…", "url": "…", "content": "…", "doc_id": "doc_b"}]},
  "recorded_at": "…", "checksum": "sha256:…"
}
```

## Modes

- **Live** — call Tavily; record request + original response; dedupe.
- **Replay (default)** — serve from cassettes/corpus; no network; no keys. Faults are applied *after* retrieval as seeded transforms.

## Request matching (see open question Q3)

Recommended policy: closed-world retrieval — the tool server ranks the task's frozen corpus deterministically for any query, so novel queries never miss. Record the match type in the event payload. If exact-match mode is used instead, a miss is a `HARNESS_ERROR`, never an agent failure.

## Requirements

Immutability · checksums (`faultline cassettes verify`) · cassette ids in run metadata · restrict file paths (no traversal) · verify every task's required docs exist before the grid.

## Reproducibility caveat

Replay fixes **tool** I/O only. LLM behavior may still vary. Record model id, provider, temperature, sampling, prompt version, Bifrost config, task + cassette versions, seed. Never claim full reproducibility beyond what holds.
