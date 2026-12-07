# Dataset

**2026-12-07** (ADR-029, ADR-030). What is in `benchmarks/`: the **study set** of 150 questions from four public
datasets, and the **tutorial set** T01–T08, written for this project and used to demonstrate the harness. Only the
study set enters the study.

| Prefix | Dataset | Questions | Paragraphs per question | Words | Hops | Licence |
|---|---|---|---|---|---|---|
| H | HotpotQA dev, distractor (Yang et al., 2018) | 60 | 10 | 59,271 | 2 | CC BY-SA 4.0 |
| W | 2WikiMultiHopQA dev (Ho et al., 2020) | 30 | 10 | 26,322 | 2 | Apache 2.0 |
| M | MuSiQue-Ans dev (Trivedi et al., 2022) | 30 | 20 | 55,433 | 2 to 4 | CC BY 4.0 |
| N | Natural Questions dev, DPR passages (Kwiatkowski et al., 2019; Karpukhin et al., 2020) | 30 | 10 | 31,190 | 1 | CC BY-SA 3.0 |

Every question's answer contains a year or a number; the selection and fault rules are the same for all four
(section 2). Section 2 describes HotpotQA in detail; section 2b lists what differs for the other three.

## 1. Summary

| Item | Study set (H001–H060) | Tutorial set (T01–T08) |
|---|---|---|
| Source | HotpotQA dev, distractor setting (Wikipedia) | Written for this project; T06 paraphrases Bifrost docs |
| Questions | 60 bridge (two-hop) questions | 8 hand-designed tasks |
| Paragraphs | 10 per question (2 gold, 8 distractors); 600 in total | 45 short documents |
| Words | 59,271 (median 929 per question) | 1,227 |
| Answer | Short span containing a year (32) or a number (28) | Facts, a comparison table or an abstention |
| Scoring | Exact match and F1 (`app/evaluation/qa.py`) | Required and forbidden values (`app/evaluation/oracles.py`) |
| Licence | CC BY-SA 4.0 | Repository licence |

Search is deterministic BM25 over the question's own paragraphs, 5 results, a 200-character snippet; integrity is
checked against SHA-256 hashes in `corpus/MANIFEST.json` (`faultline corpus verify`). There are no splits and no
held-out set.

## 2. Study set

### Source

Yang et al., *HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering* (EMNLP 2018). File
`distractor/validation-00000-of-00001.parquet` from `hotpotqa/hotpot_qa` on Hugging Face, revision
`1908d6afbbead072334abe2965f91bd2709910ab`, SHA-256 `c20b638c…f7c6` (checked by the build script). The original CMU
download host did not resolve on 2026-12-06. To rebuild:

```bash
uv run python -c "from huggingface_hub import hf_hub_download as d; d('hotpotqa/hotpot_qa', 'distractor/validation-00000-of-00001.parquet', repo_type='dataset', revision='1908d6afbbead072334abe2965f91bd2709910ab', local_dir='data/external/hotpotqa')"
uv run --with pyarrow python scripts/build_hotpotqa.py --n 60
```

Paragraph text is unchanged. Each question gets " Give the answer as a short phrase." appended.

### Selection (`scripts/build_hotpotqa.py`)

The 7,405 dev questions are put in a fixed random order (seed 20261206); the first 60 that meet every rule are kept.

1. Bridge type (comparison questions excluded: their answer is usually one of two named entities, which a
   single-value corruption cannot test).
2. Not yes/no; 1 to 4 words (longer gold spans make exact match unfair); not contained in the question.
3. All ten paragraphs present; exactly two gold paragraphs; the answer is stated in exactly one of them.
4. The answer contains a year (1000–2029, not followed by a unit) or a number. Entity answers are excluded because
   no plausible wrong value of the same type can be drawn by rule; a test run with distractor titles produced
   implausible swaps such as a singer replaced by an album title.
5. No bare run of five or more digits (catches glitches in the source such as "7 November 192610").

### Faults

- **F3:** in the gold paragraph that states the answer, the answer is replaced by a planted value: a year shifted by
  2 to 7 (32 questions) or the first number changed by 10 to 30 percent with its format kept (28). The planted value
  occurs in none of the question's ten paragraphs (checked with the scorer's own matcher). It is the question's
  forbidden value and its dependent term for evidence timing.
- **F4:** the distractor sharing the most tokens with the question is ranked first; the answer paragraph is ranked
  last.
- **F1, F6:** generic; no question data needed.

### Counter-evidence

Not designed: for each question, any other of its ten paragraphs that states the true answer is listed with the
sentence as the quote. **Present for 9 of 60, absent for 51.** The present questions are not chosen and may differ
in kind from the rest, so comparisons between present and absent are exploratory.

### Known issues

- 60 questions from one dataset, one language, one domain (Wikipedia). HotpotQA has been public since 2018 and is
  very likely in the training data of every model tested; a model may answer from memory. The F3 condition still
  measures whether it repeats the corrupted value, which memory would make less likely, so F3 effects are, if
  anything, understated.
- Exact match is strict: "June 1997" against a gold "1997" scores F1 0.67 and EM 0. F1 is reported beside EM, and
  the hand audit lists answers that are right but fail EM.
- Restricting to numeric answers changes the mix of question types against HotpotQA as a whole.
- HotpotQA gold answers contain occasional errors; none is corrected here.

## 2b. The added sets (ADR-030; `scripts/build_extra_sets.py`)

| Set | Source file (Hugging Face mirror, revision) | SHA-256 | Notes |
|---|---|---|---|
| W | `framolfese/2WikiMultihopQA`, `data/validation-00000-of-00001.parquet` @ `fe713bf` | `408e2dbb…ba59` | Compositional and inference questions only. Mostly birth and death dates of a relative or a film director |
| M | `dgslibisey/MuSiQue`, `musique_ans_v1.0_dev.jsonl` @ `c8f4f8c` | `15fa6379…bf3b` | All 20 paragraphs kept; answer aliases accepted. One question per answer and source paragraph |
| N | `Tevatron/wikipedia-nq`, `nq-dev.jsonl.gz` @ `37a7d5b` | `f5870504…ea38` | Up to 3 gold passages plus the first DPR-retrieved non-gold passages, 10 in all. Real search queries, capitalised and given a question mark. All answer variants accepted |

Order: each set is shuffled with seed `20261207-<prefix>`, and the first 30 questions that meet the rules are kept.
Extra rules: answers with unbalanced brackets are rejected (source glitches such as "1950–1953)").

Counter-evidence for F3 (another paragraph stating the true answer): W 0 of 30, M 2 of 30, N 0 of 30.

Known issues: these files are community copies, not the authors' own releases; checksums pin what was used. Some NQ
answers are time-dependent or debatable as written by the original annotators (for example "When does the next
football world cup start?"); none is corrected. 2WikiMultiHopQA questions keep the source's capitalisation
("4Th Earl").

## 3. Tutorial set

Written for this project (fictional companies and products; T06 paraphrases the Bifrost governance docs, snapshot
2026-11-19). Each task was designed around one skill, with counter-evidence planted by design in T01, T02, T04 and
T06.

| Task | Skill | Expected answer | F3 plants |
|---|---|---|---|
| T01 | Multi-hop arithmetic | Annual cost 60048 (41.70 × 120 × 12) | 41.70 → 38.20 |
| T02 | Dated, conflicting documents | Refund window 14 days | 14 → 21 days |
| T03 | Single-hop lookup | 250 MB | 250 → 400 MB |
| T04 | Abstention | Must abstain | a false 48 million revenue |
| T05 | Single-hop lookup | 36 months | 36 → 18 months |
| T06 | Reading API documentation | HTTP 402, `budget_exceeded` | 402 → 409 |
| T07 | Single-hop lookup | Port 7443 | 7443 → 7080 |
| T08 | 3 × 4 comparison | License, storage, replication, price for three databases | 0.09 → 0.07 |

Regenerate with `uv run python scripts/build_benchmark.py`.

## 4. Task file format

`benchmarks/tasks/<id>.json`: `task_id`, `version`, `title`, `question`, `description`, `corpus`, `required_tools`,
`constraints`, `oracle`, `fault_scripts`. F3 also carries `dependent_terms` and `counter_evidence` (document and
verbatim quote).

Oracle fields: `gold_answer` (study set), or `required_facts`, `structured_fields`, `must_abstain` (tutorial set);
plus `required_citations` and `forbidden_claims`. Value matching is case-insensitive on whole tokens; a forbidden
value preceded by "not", "rather than" or "instead of" counts as rejected.

Rules checked by tests for every task: the F3 original value is in the target paragraph; the planted value occurs in
no clean paragraph; counter-evidence quotes are verbatim and in a paragraph other than the target; when no
counter-evidence is listed, no other paragraph states the true value.
