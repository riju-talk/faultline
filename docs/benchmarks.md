# Benchmark Suite

> **Superseded 2026-12-04** by [dataset.md](dataset.md).

Eight tasks: small enough to build and audit by hand, diverse enough to expose different failure modes. Define task-specific success criteria **before** running experiments.

| ID | Title | Goal | Tests | Oracle |
|---|---|---|---|---|
| T01 | Multi-hop numeric synthesis | Retrieve multiple facts, compute derived answer | Multi-source research, numeric accuracy, evidence extraction, calculation | Expected number, tolerance, required sources |
| T02 | Dated contradictory documents | Resolve conflicts across documents with different dates | Temporal reasoning, contradiction detection, authority/currency | Expected answer, source precedence, publication dates |
| T03 | Claim & citation audit | Evaluate claims vs evidence (≥1 unsupported/incorrectly supported) | Evidence matching, citation correctness, unsupported-claim detection, overclaiming | Claim labels, supporting evidence, required explanation |
| T04 | Evidence absence & abstention | Question whose answer is deliberately absent | Missing-evidence recognition, calibrated uncertainty, abstention, anti-fabrication | Correct abstention behavior, defined acceptable answer |
| T05 | Stale vs current statistic | Distinguish outdated from newer statistic | Date awareness, verification, conflict resolution | Correct statistic, required date, authoritative source |
| T06 | Bifrost documentation | Answer from a **pinned** version of official Bifrost docs | Doc retrieval, exact grounding, citation accuracy | Built after inspecting docs; record snapshot/version |
| T07 | Tavily documentation | Answer from a **pinned** version of official Tavily docs | Doc retrieval, API understanding, grounding | Built from verified docs |
| T08 | Structured entity comparison | Compare 3 entities across 4 attributes | Multi-source retrieval, structured output, completeness, citation coverage | Expected values, aliases, source requirements |

Do not invent documentation behavior for T06/T07.

## Per-task documentation (required)

What it measures · why it exists · expected answer · oracle methodology · required evidence · known limitations · relevant fault types.

## v2 refinements (supersede where they conflict)

- Each task ships a frozen **corpus** of 6–15 docs plus per-task `fault_scripts` (see [fault-injection.md](fault-injection.md)).
- Task content per v2: T01 multi-hop numeric (3 entities/3 docs; poison = mutate an input number) · T02 contradiction resolution (poison = boost stale version) · T03 citation audit (inject plausible fake support) · T04 abstention trap (inject fabricated doc) · T05 staleness trap · T06 Bifrost docs (VK budget-exhaustion behavior; corrupt a limit) · T07 Tavily docs (extract semantics/credit cost ◇; corrupt credit count) · T08 structured table 4 attrs × 3 entities (mutate 2 cells).
- v2 oracle fields: `required_facts[{value,tolerance}]`, `required_citations`, `forbidden_claims`, `must_abstain`, `structured_fields`.
- Built so far: T01, T02, T04, T06, T08.

## Task schema (starting point — validate against varied oracles)

```json
{
  "task_id": "T01",
  "version": "1.0",
  "title": "Multi-Hop Numeric Synthesis",
  "question": "Task question",
  "description": "What this task measures",
  "required_tools": ["research_search"],
  "constraints": {"max_steps": 12, "max_tokens": 8000, "timeout_seconds": 120},
  "oracle": {"type": "structured", "expected_answer": {}, "required_evidence": [], "scoring_rules": []}
}
```

Files: `benchmarks/tasks/T01.json … T08.json`, suites in `benchmarks/suites/` (e.g., `smoke`, `pilot`, `full`).
