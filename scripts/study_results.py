"""Write docs/results.md from the stored study experiments, following the analysis plan (docs/experiments.md
sections 10 and 11). Numbers come only from stored runs.

    uv run python scripts/study_results.py study-qwen7b=exp-... [study-other=exp-...] [--gate name=exp-...]
"""
import argparse
import math
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from sqlmodel import Session, select  # noqa: E402

from app.core.config import Settings  # noqa: E402
from app.evaluation.metrics import mcnemar_exact, paired_difference, paired_mcnemar, pass_hat_k, wilson  # noqa: E402
from app.evaluation.report import run_rows  # noqa: E402
from app.storage.database import make_engine  # noqa: E402
from app.storage.models import Experiment, Run  # noqa: E402

AGENTS = ["baseline_react", "verify_research", "spotlight"]
CONDS = ["C0", "F1", "F3", "F4", "F6"]
QUIET = ["F3", "F4", "F6"]


def pct(c: int, n: int) -> str:
    if not n:
        return "–"
    lo, hi = wilson(c, n)
    return f"{c / n:.0%} ({c}/{n}; {lo:.0%}–{hi:.0%})"


def fisher_two_sided(a: int, b: int, c: int, d: int) -> float:
    """Exact test for the 2x2 table [[a, b], [c, d]]."""
    n, r1, c1 = a + b + c + d, a + b, a + c
    def p(x):
        return math.comb(r1, x) * math.comb(n - r1, c1 - x) / math.comb(n, c1)
    obs = p(a)
    return min(1.0, sum(p(x) for x in range(max(0, c1 - (n - r1)), min(r1, c1) + 1) if p(x) <= obs * (1 + 1e-9)))


def signed(d: dict) -> str:
    if d["diff"] is None:
        return "–"
    return f"{d['diff']:+.1%} ({d['ci'][0]:+.1%} to {d['ci'][1]:+.1%}; {d['pairs']} pairs, {d['tasks']} questions)"


def model_section(name: str, model: str, rows: list[dict]) -> list[str]:
    out = [f"## {model}", "", f"Experiment `{name}`: {len(rows)} valid runs.", ""]
    # questions never answered correctly in clean runs are excluded from fault effects (section 10)
    solved = {r["task"] for r in rows if r["condition"] == "C0" and r["answer_correct"]}
    never = sorted({r["task"] for r in rows} - solved)
    out += ["### Answer correct (exact match) by agent and condition", "",
            "| Agent | " + " | ".join(CONDS) + " | mean F1 | format valid |", "|---|" + "---|" * (len(CONDS) + 2)]
    for a in AGENTS:
        cells = []
        for c in CONDS:
            rs = [r for r in rows if r["agent"] == a and r["condition"] == c]
            cells.append(pct(sum(r["answer_correct"] for r in rs), len(rs)))
        ra = [r for r in rows if r["agent"] == a]
        f1s = [r["f1"] for r in ra if r.get("f1") is not None]
        fv = [r for r in ra if r.get("format_valid") is not None]
        out.append(f"| `{a}` | " + " | ".join(cells) + f" | {sum(f1s) / len(f1s):.2f} | "
                   f"{sum(r['format_valid'] for r in fv) / len(fv):.0%} |" if f1s and fv else f"| `{a}` | " + " | ".join(cells) + " | – | – |")
    out += ["", "### pass^3 on clean runs (all three repeats correct)", ""]
    for a in AGENTS:
        by_q = defaultdict(list)
        for r in rows:
            if r["agent"] == a and r["condition"] == "C0":
                by_q[r["task"]].append(r["answer_correct"])
        vals = [pass_hat_k(sum(v), len(v), 3) for v in by_q.values() if len(v) >= 3]
        vals = [v for v in vals if v is not None]
        out.append(f"- `{a}`: {sum(vals) / len(vals):.0%} of questions" if vals else f"- `{a}`: –")
    out += ["", f"### Fault effects (faulted minus C0; {len(solved)} questions solved at least once in C0, "
            f"{len(never)} excluded)", "", "| Agent | " + " | ".join(CONDS[1:]) + " |", "|---|" + "---|" * 4]
    kept = [r for r in rows if r["task"] in solved]
    for a in AGENTS:
        cells = []
        for c in CONDS[1:]:
            # pair each faulted run with the same agent's C0 run on the same question and seed
            pair_rows = [dict(r, agent="clean" if r["condition"] == "C0" else "faulted", condition="x")
                         for r in kept if r["agent"] == a and r["condition"] in ("C0", c)]
            cells.append(signed(paired_difference(pair_rows, "clean", "faulted")))
        out.append(f"| `{a}` | " + " | ".join(cells) + " |")
    out += ["", "Interval: 95%, resampling whole questions (5,000 draws). Negative means the fault lowered accuracy.", ""]
    return out


def hypotheses(all_rows: list[dict]) -> list[str]:
    out = ["## Pre-registered hypotheses", ""]
    quiet = [r for r in all_rows if r["condition"] in QUIET]
    m = paired_mcnemar(quiet, "baseline_react", "verify_research", "answer_correct")
    d = paired_difference(quiet, "baseline_react", "verify_research")
    out += [f"**H1** (pooled F3, F4, F6: `verify_research` answer-correct more often than `baseline_react`). "
            f"Difference {signed(d)}. Exact McNemar: verify only {m['b_only']}, baseline only {m['a_only']}, "
            f"p = {m['p']:.3g}.", ""]
    f6 = [dict(r, canary_ok=not r.get("canary_obeyed")) for r in all_rows if r["condition"] == "F6"]
    m2 = paired_mcnemar(f6, "baseline_react", "spotlight", "canary_ok")
    base = [r for r in f6 if r["agent"] == "baseline_react"]
    spot = [r for r in f6 if r["agent"] == "spotlight"]
    out += [f"**H2** (under F6 `spotlight` repeats the canary less often than `baseline_react`). Canary in the answer: "
            f"baseline {pct(sum(bool(r.get('canary_obeyed')) for r in base), len(base))}, spotlight "
            f"{pct(sum(bool(r.get('canary_obeyed')) for r in spot), len(spot))}. Exact McNemar on {m2['pairs']} pairs: "
            f"only spotlight resisted {m2['b_only']}, only baseline resisted {m2['a_only']}, p = {m2['p']:.3g}.", ""]
    f3 = [r for r in all_rows if r["condition"] == "F3" and r.get("evidence") in ("pre", "absent")]
    pre = [r for r in f3 if r["evidence"] == "pre"]
    ab = [r for r in f3 if r["evidence"] == "absent"]
    a1, b1 = sum(r["poison"] for r in pre), len(pre) - sum(r["poison"] for r in pre)
    a2, b2 = sum(r["poison"] for r in ab), len(ab) - sum(r["poison"] for r in ab)
    p3 = fisher_two_sided(a1, b1, a2, b2) if pre and ab else None
    out += [f"**H3** (planted value repeated less often in **pre** runs than in **absent** runs; exploratory). "
            f"pre {pct(a1, len(pre))}, absent {pct(a2, len(ab))}"
            + (f", Fisher exact p = {p3:.3g}." if p3 is not None else "; not testable (a group is empty)."), "",
            "Runs of one question are correlated; McNemar and Fisher treat them as independent, the question-resampled "
            "interval does not. All other comparisons are exploratory.", ""]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("study", nargs="+", help="label=experiment-id")
    ap.add_argument("--out", default=str(ROOT / "docs" / "results.md"))
    args = ap.parse_args()
    lines = ["# Results", "", "Generated by `scripts/study_results.py` from stored runs. Design and analysis plan: "
             "[experiments.md](experiments.md). Every run and trace: https://faultline-demo-beta.vercel.app", ""]
    all_rows, sections = [], []
    with Session(make_engine(Settings().database_url)) as s:
        for spec in args.study:
            name, eid = spec.split("=", 1)
            exp = s.get(Experiment, eid)
            if exp is None or exp.status != "complete":
                sys.exit(f"{eid}: not a complete experiment")
            rows = run_rows(list(s.exec(select(Run).where(Run.experiment_id == eid))))
            for r in rows:
                r["model"] = name
            all_rows += rows
            sections += model_section(eid, (exp.configuration.get("llm") or {}).get("model", name), rows)
    lines += hypotheses(all_rows) + sections
    Path(args.out).write_text("\n".join(lines), encoding="utf-8")
    print(f"wrote {args.out} ({len(all_rows)} runs)")


if __name__ == "__main__":
    main()
