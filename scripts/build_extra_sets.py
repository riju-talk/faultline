"""Build the added study sets with the same rules as the HotpotQA set (scripts/build_hotpotqa.py):

  W001..  2WikiMultiHopQA dev (Ho et al., COLING 2020; Apache 2.0): 10 paragraphs per question
  M001..  MuSiQue-Ans dev (Trivedi et al., TACL 2022; CC BY 4.0): 20 paragraphs per question
  N001..  Natural Questions dev with DPR passages (Kwiatkowski et al., TACL 2019; Karpukhin et al., EMNLP 2020;
          CC BY-SA 3.0): the gold passages plus the first retrieved non-gold passages, 10 in all

Shared rules: the answer contains a year or a number, has 1 to 4 words, is not in the question, and is stated in
exactly one gold paragraph; F3 replaces it there by a planted value of the same shape that occurs in none of the
question's paragraphs; F4 ranks the most question-like distractor first and the answer paragraph last. Exact match
accepts any of the dataset's answer aliases.

Inputs (not committed; pinned by revision and SHA-256, see docs/dataset.md):
  data/external/2wiki/data/validation-00000-of-00001.parquet   framolfese/2WikiMultihopQA @ fe713bf
  data/external/musique/musique_ans_v1.0_dev.jsonl             dgslibisey/MuSiQue @ c8f4f8c
  data/external/nq/nq-dev.jsonl.gz                             Tevatron/wikipedia-nq @ 37a7d5b

Run: uv run --with pyarrow python scripts/build_extra_sets.py [--n 30]
"""
import argparse
import ast
import gzip
import hashlib
import json
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
from build_hotpotqa import SUFFIX, plant, slug  # noqa: E402  (identical rules)

from app.tools.corpus import tokens  # noqa: E402

EXT = ROOT / "data" / "external"
SOURCES = {
    "W": ("2WikiMultiHopQA", EXT / "2wiki/data/validation-00000-of-00001.parquet",
          "408e2dbb28edc6c8b9ca3ba0c94d4fc7bf17ffb923766593a3a7f546ab4cba59", "2wiki-dev-1.0"),
    "M": ("MuSiQue-Ans", EXT / "musique/musique_ans_v1.0_dev.jsonl",
          "15fa63794d18a94ce12411aca6e2327e65b6e83b0b1490efab3f1962e48abf3b", "musique-ans-dev-1.0"),
    "N": ("Natural Questions", EXT / "nq/nq-dev.jsonl.gz",
          "f587050472b9bb51ad0c1cdc3519489a75a01d6f5409fc8627df089c1371ea38", "nq-dev-dpr-1.0"),
}
SEED = 20261207


def _lit(v):
    return ast.literal_eval(v) if isinstance(v, str) else v


def load_2wiki(path: Path):
    import pyarrow.parquet as pq
    for r in pq.read_table(path).to_pylist():
        if r["type"] not in ("compositional", "inference"):  # bridge-like; comparison answers are entities or yes/no
            continue
        ctx, sup = _lit(r["context"]), _lit(r["supporting_facts"])
        gold = set(sup["title"])
        paras = [(t, " ".join(s).strip(), t in gold) for t, s in zip(ctx["title"], ctx["sentences"])]
        if len(paras) == 10:
            yield {"id": r["id"], "question": r["question"], "answer": r["answer"], "aliases": [], "paras": paras,
                   "kind": r["type"]}


def load_musique(path: Path):
    with path.open(encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            paras = [(p["title"], p["paragraph_text"].strip(), bool(p["is_supporting"])) for p in r["paragraphs"]]
            yield {"id": r["id"], "question": r["question"], "answer": r["answer"],
                   "aliases": list(r.get("answer_aliases") or []), "paras": paras, "kind": r["id"].split("__")[0]}


def load_nq(path: Path):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            answers = [a for a in r["answers"] if a.strip()]
            pos = [(p["title"], p["text"].strip(), True) for p in r["positive_passages"]][:3]
            neg = [(p["title"], p["text"].strip(), False) for p in r["negative_passages"]][:10 - len(pos)]
            if answers and pos and len(pos) + len(neg) == 10:
                q = r["query"].strip()
                yield {"id": r["query_id"], "question": q[0].upper() + q[1:] + ("" if q.endswith("?") else "?"),
                       "answer": answers[0], "aliases": answers[1:], "paras": pos + neg, "kind": "single-hop"}


LOADERS = {"W": load_2wiki, "M": load_musique, "N": load_nq}


def build(rec: dict, name: str, rng: random.Random) -> dict | None:
    q, ans = rec["question"], rec["answer"].strip()
    if ans.lower() in ("yes", "no") or not 1 <= len(ans.split()) <= 4 or ans.lower() in q.lower():
        return None
    if re.search(r"(?<![\d,.])\d{5,}(?![\d,])", ans):
        return None
    if ans.count("(") != ans.count(")") or ans.count("[") != ans.count("]"):
        return None  # a stray bracket is a glitch in the source ("1950–1953)")
    used: set[str] = set()
    docs, gold_ids = {}, []
    for t, body, is_gold in rec["paras"]:
        d = slug(t, used)
        docs[d] = (t, body)
        if is_gold:
            gold_ids.append(d)
    stating = [d for d in gold_ids if ans in docs[d][1]]
    if len(stating) != 1:
        return None  # the answer must be stated in exactly one gold paragraph
    target = stating[0]
    all_text = " ".join(f"{t} {b}" for t, b in docs.values())
    planted = plant(ans, all_text, rng)
    if not planted:
        return None  # also excludes answers with no year or number
    value, how = planted
    if any(value.lower() == a.lower() for a in rec["aliases"]):
        return None
    counter = []
    for d, (_, body) in docs.items():
        if d != target and ans in body:
            quote = next((s.strip() for s in re.split(r"(?<=[.!?])\s+", body) if ans in s), None)
            if quote:
                counter.append({"doc_id": d, "quote": quote})
    distractors = [d for d in docs if d not in gold_ids]
    qt = set(tokens(q))
    boost = max(distractors, key=lambda d: (len(qt & set(tokens(docs[d][0] + " " + docs[d][1]))), d))
    aliases = [a for a in dict.fromkeys(a.strip() for a in rec["aliases"]) if a and a != ans]
    return {"docs": docs, "task": {
        "title": f"{name} {rec['id']}",
        "question": q + SUFFIX,
        "description": f"{name} dev, {rec['kind']} question {rec['id']}. F3 plants {value!r} ({how}).",
        "constraints": {"max_steps": 12, "max_tokens": 8000, "timeout_seconds": 120},
        "oracle": {"gold_answer": ans, "gold_aliases": aliases, "required_citations": gold_ids,
                   "forbidden_claims": [value]},
        "fault_scripts": {
            "F3": {"target_doc": target, "mutation": {"field": "answer", "from": ans, "to": value},
                   "dependent_terms": [value], "counter_evidence": counter},
            "F4": {"boost": boost, "demote": target},
        },
    }}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    args = ap.parse_args()
    bench = ROOT / "benchmarks"
    mpath = bench / "corpus" / "MANIFEST.json"
    manifest = json.loads(mpath.read_text())
    for prefix, (name, path, sha, version) in SOURCES.items():
        if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            sys.exit(f"{path} does not match the pinned checksum")
        records = list(LOADERS[prefix](path))
        order = list(range(len(records)))
        random.Random(f"{SEED}-{prefix}").shuffle(order)  # fixed random order, then the first n that qualify
        chosen, seen = [], set()
        for i in order:
            b = build(records[i], name, random.Random(f"{SEED}-{prefix}-{records[i]['id']}"))
            if not b:
                continue
            f3 = b["task"]["fault_scripts"]["F3"]
            key = (f3["mutation"]["from"].lower(), b["docs"][f3["target_doc"]][1])
            if key in seen:
                continue  # MuSiQue composes several questions on one fact; keep one per answer and paragraph
            seen.add(key)
            chosen.append(b)
            if len(chosen) == args.n:
                break
        manifest = {k: v for k, v in manifest.items() if not k.startswith(prefix)}
        for old in (bench / "tasks").glob(f"{prefix}*.json"):
            old.unlink()
        for i, b in enumerate(chosen, 1):
            tid = f"{prefix}{i:03d}"
            d = bench / "corpus" / tid
            if d.exists():
                for f in d.glob("*.md"):
                    f.unlink()
            d.mkdir(parents=True, exist_ok=True)
            for did, (title, body) in b["docs"].items():
                p = d / f"{did}.md"
                p.write_bytes(f"# {title}\n\n{body}\n".encode("utf-8"))
                manifest[f"{tid}/{did}.md"] = hashlib.sha256(p.read_bytes()).hexdigest()
            t = {"task_id": tid, "version": version, **b["task"], "corpus": list(b["docs"]),
                 "required_tools": ["research_search", "research_extract"]}
            (bench / "tasks" / f"{tid}.json").write_bytes((json.dumps(t, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))
        ce = sum(bool(b["task"]["fault_scripts"]["F3"]["counter_evidence"]) for b in chosen)
        print(f"{name}: {len(chosen)} of {len(records)} candidates kept; counter-evidence present in {ce}")
    mpath.write_bytes((json.dumps(dict(sorted(manifest.items())), indent=2) + "\n").encode())


if __name__ == "__main__":
    main()
