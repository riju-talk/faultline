"""Hand audit of the automatic scoring (docs/experiments.md section 12).

`sample` draws runs at random with a fixed seed, stratified by condition, and writes a CSV for a person to fill in.
`agreement` reads the filled-in CSV back and reports how often the person and the scorer agree, with Cohen's kappa.
The person sees the automatic verdict; that is stated in the report, since it can bias the reader towards agreeing.
"""
import csv
import random
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

FIELDS = ["run_id", "trace_url", "task", "condition", "agent", "seed", "gold", "answer", "auto_correct",
          "auto_evidence_label", "human_correct", "human_evidence_label", "notes"]
LABELS = {"pre", "late", "absent", "no-use", "undecidable"}


def sample(rows: list[dict], n: int, seed: int) -> list[dict]:
    """n runs, spread as evenly as possible over conditions, each condition shuffled with the same seed."""
    rng = random.Random(seed)
    by_cond: dict[str, list[dict]] = defaultdict(list)
    for r in sorted(rows, key=lambda r: r["run_id"]):
        by_cond[r["condition"]].append(r)
    for v in by_cond.values():
        rng.shuffle(v)
    picked, conds = [], sorted(by_cond)
    while len(picked) < n and any(by_cond[c] for c in conds):
        for c in conds:
            if by_cond[c] and len(picked) < n:
                picked.append(by_cond[c].pop())
    return picked


def write_sheet(path: Path, rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})


def _yes(v: str) -> bool | None:
    v = (v or "").strip().lower()
    return True if v in ("1", "y", "yes", "true") else False if v in ("0", "n", "no", "false") else None


def kappa(pairs: Sequence[tuple[object, object]]) -> float | None:
    """Cohen's kappa for two raters over the same items."""
    if not pairs:
        return None
    n = len(pairs)
    cats = {x for p in pairs for x in p}
    po = sum(a == b for a, b in pairs) / n
    pe = sum((sum(a == c for a, _ in pairs) / n) * (sum(b == c for _, b in pairs) / n) for c in cats)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def agreement(path: Path) -> dict:
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    outcome = [(_yes(r["auto_correct"]), _yes(r["human_correct"])) for r in rows]
    outcome = [p for p in outcome if p[1] is not None]
    ev = [(r["auto_evidence_label"], r["human_evidence_label"].strip()) for r in rows
          if r["auto_evidence_label"] and r["human_evidence_label"].strip() in LABELS]
    return {
        "rows": len(rows),
        "outcome": {"rated": len(outcome), "agree": sum(a == b for a, b in outcome), "kappa": kappa(outcome),
                    "scorer_wrong": [r["run_id"] for r in rows if _yes(r["human_correct"]) is not None
                                     and _yes(r["human_correct"]) != _yes(r["auto_correct"])]},
        "evidence": {"rated": len(ev), "agree": sum(a == b for a, b in ev), "kappa": kappa(ev)},
        "note": "The rater saw the automatic verdicts.",
    }
