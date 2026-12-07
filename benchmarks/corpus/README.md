# Corpus

Frozen closed-world documents, one folder per task. Integrity: `faultline corpus verify` (checksums in
`MANIFEST.json`).

| Tasks | Source | Licence |
|---|---|---|
| H001–H060 (study set) | Wikipedia paragraphs from the HotpotQA dev set, distractor setting (Yang et al., *HotpotQA: A Dataset for Diverse, Explainable Multi-hop Question Answering*, EMNLP 2018), via `hotpotqa/hotpot_qa` on Hugging Face, revision `1908d6a`. Text unchanged; faults are applied at run time to copies. Built by `scripts/build_hotpotqa.py`. | CC BY-SA 4.0 |
| T01–T08 (tutorial set) | Written for this project. Fictional except T06, which paraphrases the Bifrost governance docs (snapshot 2026-11-19). Built by `scripts/build_benchmark.py`. | Repository licence |
