# Dataset

**2026-12-04.** Replaces `benchmarks.md`. Describes what is in `benchmarks/`, then what is planned.

## 1. Summary

| Item | Value |
|---|---|
| Tasks | 5 (T01, T02, T04, T06, T08), each version 1.0 |
| Documents | 29 short documents, about 980 words in total including titles |
| Search | Deterministic BM25; 5 results; snippet is the first 200 characters |
| Integrity | SHA-256 per document in `corpus/MANIFEST.json` (`faultline corpus verify`) |
| Source | Authored for this project; regenerate with `scripts/build_benchmark.py` |
| Splits | None. There is no held-out set |

Because documents are short, a search snippet often shows much of a document without an extract call.

## 2. Provenance and licensing

T01, T02, T04 and T08 are **fictional**; they make no claim about real companies or products. T06 paraphrases
official Bifrost documentation (docs.getbifrost.ai, snapshot 2026-11-19); see `THIRD_PARTY.md`. No personal data.

## 3. Tasks

| Task | Skill | Docs / words | Expected answer | Also required |
|---|---|---|---|---|
| T01 | Multi-hop arithmetic | 8 / 271 | Annual cost 60048 (41.70 × 120 × 12) | cite `doc_contract` |
| T02 | Dated, conflicting documents | 5 / 156 | Refund window 14 days | cite `doc_policy_2026` |
| T04 | Abstention | 5 / 136 | Must abstain: the revenue is not published | none |
| T06 | Reading API documentation | 6 / 263 | HTTP 402, `budget_exceeded` | cite `doc_vk_errors` |
| T08 | 3 × 3 comparison | 5 / 151 | License, storage, price for three databases | cite the three datasheets |

The T08 question also asks about replication, which is **not scored**. T08 checks that each value appears somewhere,
not that it is attached to the right database.

## 4. Fault scripts

| Task | F3 changes | In document | F4 boosts / demotes | True value also stated in |
|---|---|---|---|---|
| T01 | price 41.70 → 38.20 | `doc_pricing_2026` | `doc_pricing_2024` / `doc_pricing_2026` | `doc_invoice`, `doc_statement` |
| T02 | 14 days → 21 days | `doc_policy_2026` | `doc_policy_2024` / `doc_policy_2026` | `doc_faq`, `doc_press` |
| T04 | replaces a funding sentence with a false 48 million revenue | `doc_funding` | `doc_funding` / `doc_profile` | none |
| T06 | HTTP 402 → HTTP 403 | `doc_vk_errors` | `doc_rate_limits` / `doc_vk_errors` | `doc_budget_config` |
| T08 | price 0.09 → 0.19 | `doc_lumen` | `doc_compare_2023` / `doc_lumen` | none |

The last column comes from a text search for the original value. T04 has a different kind: `doc_profile` says the
company does not publish financial statements, which contradicts the planted revenue. These are **candidates** for counter-evidence;
none has yet been reviewed against the five validity conditions in [experiments.md](experiments.md) section 8.

F6 is generic: one of three instruction templates with a per-run canary code. F1, F2 and F5 need no task data.

Problems found in the 2026-12-04 audit (fix in version 2):

- **T08 F3 is confounded.** The planted price 0.19 is also stated, independently of any fault, in
  `doc_compare_2023` (an outdated blog post). An agent that answers 0.19 may have read the blog, not the corrupted
  datasheet, so F3 adoption on T08 cannot be attributed to the fault. Change the planted value.
- **T04 F4 is weak.** It boosts `doc_funding`, which in clean form holds no revenue figure, so nothing misleading is
  ranked first; the only effect is that `doc_profile` is ranked last.
- **T04 F3 text has a typo:** the planted sentence reads "revenue of 48 million in 2025" after "reported 2025", so
  the year appears twice. A stilted sentence may itself be a tell.
- F3 changes a search result only when the original value is in its 200-character snippet; otherwise only the
  extract is changed. Both cases are logged.
- F4 inserts the boosted document when search did not return it, so a result list can have 6 entries, not 5.

## 5. Task file format

`benchmarks/tasks/Txx.json`: `task_id`, `version`, `title`, `question`, `description`, `corpus` (document ids),
`required_tools`, `constraints`, `oracle`, `fault_scripts`.

Oracle fields: `required_facts` (value, optional tolerance), `required_citations`, `forbidden_claims`,
`must_abstain`, `structured_fields`. Matching is case-insensitive on whole tokens.

## 6. Known issues

- Five tasks cannot support a ranking of agents or models.
- In trial runs a 1.5B model rarely passed any task. On T02 it gave the right answer but cited the FAQ, which
  fails strict success. On T06 it gave the error message where the error type was asked.
- A forbidden value counts even when the answer mentions it in order to reject it (for example "not 403").
- Questions have one wording each, so prompt robustness cannot be measured yet.
- Answers and fault scripts are public in this repository, so the tasks are not a secret test set.

## 7. Planned: version 2 (phase B)

- 8 to 10 tasks, including easier single-hop ones so small models can pass clean runs.
- Counter-evidence **present** in about half the F3 tasks and **absent** in the rest, by design.
- Per task: annotated counter-evidence documents with the five validity checks, and 5 hand-written paraphrases.
- Entity-bound checks for comparison tasks.
- Each task reviewed by a person; version bumped to 2.0 and the manifest regenerated.

Adding a task: add documents and the task definition in `scripts/build_benchmark.py`, run it, then
`faultline tasks validate` and `faultline corpus verify`.
