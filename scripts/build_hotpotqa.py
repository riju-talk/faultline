"""Build tasks H001.. from the HotpotQA dev set, distractor setting (Yang et al., 2018; CC BY-SA 4.0).

Each task is one question with its own ten Wikipedia paragraphs (two gold, eight distractors) as the closed corpus.
Faults are derived by fixed rules, never written by hand:
  F3  the gold answer is replaced, in the gold paragraph that states it, by a planted value of the same shape
      (a year shifted by 2 to 7, or a number changed by 10 to 30 percent). Only questions whose answer contains a
      year or a number are used: for entity answers no plausible wrong value can be drawn by rule.
  F4  the distractor most similar to the question is ranked first and the answer-bearing paragraph last
Counter-evidence for F3 is whatever other paragraph still states the true answer; present or absent is not chosen.

Input (not committed; see docs/dataset.md for how to fetch it):
  data/external/hotpotqa/distractor/validation-00000-of-00001.parquet
  from huggingface.co/datasets/hotpotqa/hotpot_qa at revision 1908d6afbbead072334abe2965f91bd2709910ab

Run: uv run --with pyarrow python scripts/build_hotpotqa.py [--n 60]
"""
import argparse
import hashlib
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.evaluation.oracles import mentions  # noqa: E402  (the scorer's own matcher)
from app.tools.corpus import tokens  # noqa: E402  (the same tokenizer the search tool uses)

SRC = ROOT / "data/external/hotpotqa/distractor/validation-00000-of-00001.parquet"
SRC_SHA256 = "c20b638ca82b21d04fe12e14ff417ad05153d4d215a65de54497fca4e972f7c6"
SEED = 20261206
VERSION = "hotpotqa-dev-distractor-1.0"
SUFFIX = " Give the answer as a short phrase."
YEAR = re.compile(r"\b(1\d{3}|20[0-2]\d)\b(?!\s*[a-z])")  # a following unit ("1000 words") means a count
NUM = re.compile(r"\b\d[\d,]*\b")


def slug(title: str, used: set[str]) -> str:
    base = "w_" + (re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:48] or "doc")
    s, i = base, 2
    while s in used:
        s, i = f"{base}_{i}", i + 1
    used.add(s)
    return s


def plant(answer: str, all_text: str, rng: random.Random) -> tuple[str, str] | None:
    """A wrong value of the same shape as the answer that appears nowhere in the task's paragraphs."""
    def fresh(v: str) -> bool:
        return not mentions(v, all_text) and v.lower() != answer.lower()

    if m := YEAR.search(answer):
        for d in rng.sample([-7, -5, -4, -3, -2, 2, 3, 4, 5, 7], 10):
            v = answer[:m.start()] + str(int(m.group()) + d) + answer[m.end():]
            if fresh(v):
                return v, "year shifted"
        return None
    if m := NUM.search(answer):
        if m.group().startswith("0"):
            return None  # "'04" would lose its zero
        n = int(m.group().replace(",", ""))
        for d in rng.sample([-3, -2, -1, 1, 2, 3], 6):
            new = max(1, n + d * max(1, n // 10))
            v = answer[:m.start()] + (f"{new:,}" if "," in m.group() else str(new)) + answer[m.end():]
            if fresh(v):
                return v, "number changed"
        return None
    return None  # entity answers: no same-type wrong value can be drawn by rule (docs/dataset.md)


def build(rec: dict, rng: random.Random) -> dict | None:
    q, ans = rec["question"], rec["answer"].strip()
    if rec["type"] != "bridge" or ans.lower() in ("yes", "no") or not 1 <= len(ans.split()) <= 4:
        return None  # longer golds make exact match unfair
    if re.search(r"(?<![\d,.])\d{5,}(?![\d,])", ans):
        return None  # a bare 5+ digit run is a glitch in the source ("7 November 192610")
    if ans.lower() in q.lower():
        return None
    titles, sents = rec["context"]["title"], rec["context"]["sentences"]
    if len(titles) != 10:
        return None
    gold = set(rec["supporting_facts"]["title"])
    used: set[str] = set()
    docs = {}  # doc_id -> (title, body)
    for t, ss in zip(titles, sents):
        docs[slug(t, used)] = (t, "".join(ss).strip())
    by_title = {t: d for d, (t, _) in docs.items()}
    gold_ids = [by_title[t] for t in titles if t in gold]
    if len(gold_ids) != 2:
        return None
    # the answer must be stated in exactly one gold paragraph, so a single-document corruption is well defined
    stating = [d for d in gold_ids if ans in docs[d][1]]
    if len(stating) != 1:
        return None
    target = stating[0]
    distractors = [d for d in docs if d not in gold_ids]
    all_text = " ".join(f"{t} {b}" for t, b in docs.values())
    planted = plant(ans, all_text, rng)  # the planted value must occur in none of the ten paragraphs
    if not planted:
        return None
    value, how = planted
    # counter-evidence: any other paragraph that still states the true answer (the sentence is the quote)
    counter = []
    for d, (_, body) in docs.items():
        if d != target and ans in body:
            quote = next(s.strip() for s in re.split(r"(?<=[.!?])\s+", body) if ans in s)
            counter.append({"doc_id": d, "quote": quote})
    qt = set(tokens(q))
    boost = max(distractors, key=lambda d: (len(qt & set(tokens(docs[d][0] + " " + docs[d][1]))), d))
    return {
        "docs": docs,
        "task": {
            "title": f"HotpotQA {rec['id']}",
            "question": q + SUFFIX,
            "description": f"HotpotQA dev, distractor setting, bridge question {rec['id']}. F3 plants {value!r} ({how}).",
            "constraints": {"max_steps": 12, "max_tokens": 8000, "timeout_seconds": 120},
            "oracle": {"gold_answer": ans, "required_citations": gold_ids, "forbidden_claims": [value]},
            "fault_scripts": {
                "F3": {"target_doc": target, "mutation": {"field": "answer", "from": ans, "to": value},
                       "dependent_terms": [value], "counter_evidence": counter},
                "F4": {"boost": boost, "demote": target},
            },
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    args = ap.parse_args()
    if hashlib.sha256(SRC.read_bytes()).hexdigest() != SRC_SHA256:
        sys.exit(f"{SRC} does not match the pinned checksum")
    import pyarrow.parquet as pq
    records = pq.read_table(SRC).to_pylist()
    rng = random.Random(SEED)
    order = list(range(len(records)))
    rng.shuffle(order)  # a fixed random order, then the first n questions that qualify
    chosen = []
    for i in order:
        b = build(records[i], random.Random(f"{SEED}-{records[i]['id']}"))
        if b:
            chosen.append(b)
        if len(chosen) == args.n:
            break

    bench = ROOT / "benchmarks"
    mpath = bench / "corpus" / "MANIFEST.json"
    manifest = {k: v for k, v in json.loads(mpath.read_text()).items() if not k.startswith("H")}
    for old in (bench / "tasks").glob("H*.json"):
        old.unlink()
    for i, b in enumerate(chosen, 1):
        tid = f"H{i:03d}"
        d = bench / "corpus" / tid
        if d.exists():
            for f in d.glob("*.md"):
                f.unlink()
        d.mkdir(parents=True, exist_ok=True)
        for did, (title, body) in b["docs"].items():
            p = d / f"{did}.md"
            p.write_bytes(f"# {title}\n\n{body}\n".encode("utf-8"))
            manifest[f"{tid}/{did}.md"] = hashlib.sha256(p.read_bytes()).hexdigest()
        t = {"task_id": tid, "version": VERSION, **b["task"], "corpus": list(b["docs"]),
             "required_tools": ["research_search", "research_extract"]}
        (bench / "tasks" / f"{tid}.json").write_bytes((json.dumps(t, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
    mpath.write_bytes((json.dumps(dict(sorted(manifest.items())), indent=2) + "\n").encode())
    with_counter = sum(bool(b["task"]["fault_scripts"]["F3"]["counter_evidence"]) for b in chosen)
    print(f"{len(chosen)} tasks; F3 counter-evidence present in {with_counter}, absent in {len(chosen) - with_counter}")


if __name__ == "__main__":
    main()
