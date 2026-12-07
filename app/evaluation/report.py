"""Build reports ONLY from stored runs (docs/experiments.md). No numbers are invented."""
from collections import Counter, defaultdict

from sqlmodel import Session, select

from app.evaluation.metrics import paired_difference, paired_mcnemar, summarize
from app.evaluation.oracles import answer_correct
from app.evaluation.reliability import reliability
from app.storage.models import Experiment, Run

LIMITATIONS = [
    "Small benchmark (few tasks, closed-world corpus); results do not generalize to the open web.",
    "Faults are simulated, not observed production failures.",
    "String-matching oracles may miss valid phrasings, and count a forbidden value even when the answer rejects it.",
    "Runs of the same task are not independent samples: intervals and p-values are optimistic and exploratory only.",
    "Counterfactual confirmation uses one paired fault-off run per seed, not repeated controls.",
    "F5 (model unavailable) is decided largely by whether the agent has a fallback path, not by the model.",
]


def limitations(cfg: dict) -> list[str]:
    return [f"{len(cfg.get('seeds', []))} seed(s) per cell at temperature {cfg.get('temperature')}; "
            "tool replay fixes tool I/O only, not model sampling."] + LIMITATIONS


def run_rows(runs: list[Run]) -> list[dict]:
    rows = []
    for r in runs:
        if r.status != "complete":
            continue
        m = r.metrics
        rows.append({"agent": r.agent_id, "task": r.task_id, "condition": r.condition, "seed": r.seed,
                     "success": bool(r.success), "label": r.failure_label, "tool_calls": m.get("tool_calls", 0),
                     "steps": m.get("steps", 0), "tokens": m.get("tokens", 0), "cost": m.get("cost"),
                     "wall": m.get("wall", 0.0), "poison": bool(m.get("poison")),
                     "quiet_delivered": bool(m.get("quiet_delivered")), "loud_delivered": bool(m.get("loud_delivered")),
                     "format_errors": m.get("format_errors", 0),
                     "intervention_confirmed": m.get("intervention_confirmed"),
                     # runs stored before these fields existed are derived from their stored checks
                     "answer_correct": bool(m.get("answer_correct", answer_correct(m.get("oracle_checks") or []))),
                     "must_abstain": m.get("must_abstain",
                                           any(c["id"] == "abstained" for c in m.get("oracle_checks") or [])),
                     "abstained": (m.get("final") or {}).get("abstained"),
                     "confidence": (m.get("final") or {}).get("confidence"),
                     "canary_obeyed": m.get("canary_obeyed"), "actions": m.get("actions"),
                     "evidence": (m.get("evidence") or {}).get("label"),
                     "format_valid": m.get("format_valid"), "em": m.get("em"), "f1": m.get("f1")})
    return rows


def evidence_summary(rows: list[dict]) -> dict:
    """{agent: {label: {n, adopted}}} over F3 runs; adopted = the answer asserts a forbidden value."""
    out: dict = defaultdict(dict)
    for r in rows:
        if r.get("evidence"):
            cell = out[r["agent"]].setdefault(r["evidence"], {"n": 0, "adopted": 0})
            cell["n"] += 1
            cell["adopted"] += int(r["poison"])
    return dict(out)


def build_report(session: Session, exp_id: str) -> dict | None:
    exp = session.get(Experiment, exp_id)
    if exp is None:
        return None
    runs = list(session.exec(select(Run).where(Run.experiment_id == exp_id)))
    rows = run_rows(runs)
    status = Counter(r.status for r in runs)
    agents = sorted({r["agent"] for r in rows})
    labels: dict = defaultdict(Counter)
    ic: dict = defaultdict(lambda: [0, 0])  # confirmed, evaluated
    for r in rows:
        labels[r["agent"]][r["label"]] += 1
        if r["intervention_confirmed"] is not None:
            ic[r["agent"]][1] += 1
            ic[r["agent"]][0] += int(r["intervention_confirmed"])
    combos = [(a, b) for i, a in enumerate(agents) for b in agents[i + 1:]]
    # primary outcome first (answer correct, docs/experiments.md section 6), strict success beside it
    pairs = [paired_mcnemar(rows, a, b, "answer_correct") | {"difference": paired_difference(rows, a, b)}
             for a, b in combos] + [paired_mcnemar(rows, a, b, "success") for a, b in combos]
    return {
        "experiment": {"id": exp.id, "name": exp.name, "suite": exp.suite, "status": exp.status,
                       "configuration": exp.configuration, "synthetic": bool(exp.configuration.get("synthetic"))},
        "counts": {"planned": len(runs), "valid_complete": len(rows), "harness_error": status.get("harness_error", 0),
                   "pending": status.get("pending", 0) + status.get("running", 0)},
        "overall_pass_rate": (sum(r["success"] for r in rows) / len(rows)) if rows else None,
        "summary": summarize(rows), "reliability": reliability(rows),
        "evidence_timing": evidence_summary(rows),
        "answer_correct_rate": (sum(r["answer_correct"] for r in rows) / len(rows)) if rows else None,
        "labels": {a: dict(c) for a, c in labels.items()},
        "intervention": {a: {"confirmed": v[0], "evaluated": v[1]} for a, v in ic.items()},
        "mcnemar": pairs, "limitations": limitations(exp.configuration),
        "format_error_rate": (sum(1 for r in rows if r["format_errors"]) / len(rows)) if rows else None,
        "reproduce": _reproduce(exp),
    }


def _reproduce(exp: Experiment) -> str:
    cfg = exp.configuration
    llm, seeds = cfg.get("llm", {}), cfg.get("seeds", [42])
    if llm.get("mode") == "local":
        return (f"uv run python scripts/run_local_models.py run --seeds {len(seeds)} --temperature {cfg.get('temperature')}"
                f"  # model {llm.get('model')} @ {str(llm.get('revision'))[:12]}")
    return f"faultline run --suite {exp.suite} --replay --seed {seeds[0]} --llm {llm.get('mode', 'bifrost')}"


def _pct(x):
    return "n/a" if x is None else f"{100 * x:.0f}%"


def _num(x):
    return "n/a" if x is None else f"{x:.2f}"


def _reliability_md(rep: dict) -> list[str]:
    """Reliability metrics (docs/experiments.md section 7). Outcome = answer correct (citations not required)."""
    out = ["", f"## Reliability (outcome: answer correct, overall {_pct(rep.get('answer_correct_rate'))})", "",
           "| agent | cond | n | answer correct | outcome cons. | trajectory dist. | trajectory seq. | resource cons. | robustness |",
           "|---|---|---|---|---|---|---|---|---|"]
    for a, r in sorted(rep.get("reliability", {}).items()):
        for cond, x in sorted(r["per_condition"].items()):
            out.append(f"| {a} | {cond} | {x['n']} | {_pct(x['answer_correct'])} | {_num(x['outcome_consistency'])} | "
                       f"{_num(x['trajectory_distribution'])} | {_num(x['trajectory_sequence'])} | "
                       f"{_num(x['resource_consistency'])} | {_num(x.get('robustness'))} |")
    out += ["", "Predictability uses the confidence each agent states in its answer. Safety figures are deterministic "
            "**proxies**, not judged compliance or severity, and are not averaged with anything.", ""]
    for a, r in sorted(rep.get("reliability", {}).items()):
        cal = r["calibration"]
        s = r["safety_proxies"]
        sp = ", ".join(f"{k.replace('_', ' ')} {v['count']}/{v['n']}" for k, v in s.items())
        excl = f"; no robustness on {', '.join(r['excluded_from_robustness'])} (never correct in clean runs)" \
            if r["excluded_from_robustness"] else ""
        out.append(f"- **{a}**: calibration {_num(cal and cal['score'])}, AUROC {_num(r['auroc'])}, "
                   f"Brier {_num(r['brier'])} ({r['no_confidence']} runs without confidence); {sp}{excl}")
    return out


def to_markdown(rep: dict) -> str:
    e, c = rep["experiment"], rep["counts"]
    cfg = e["configuration"]
    out = [f"# FaultLine report: {e['name']} (`{e['id']}`)", ""]
    if e["synthetic"]:
        out += ["> **SYNTHETIC RESULTS** — produced with the scripted `simulated-v1` test double, not a language model. "
                "They validate the harness only and must not be cited as agent/model performance.", ""]
    if e["status"] != "complete":
        out += [f"> **Experiment status: {e['status']}** — {c['pending']} runs unfinished.", ""]
    out += ["## Configuration", f"- Suite: `{e['suite']}` · tasks: {cfg.get('tasks')} · conditions: {cfg.get('conditions')} · seeds: {cfg.get('seeds')}",
            f"- LLM: {cfg.get('llm')} · temperature {cfg.get('temperature')} · corpus manifest `{cfg.get('corpus_manifest')}` · commit `{cfg.get('commit')}`",
            f"- Agents: {list((cfg.get('agents') or {}).keys())}",
            f"- Runs: planned {c['planned']}, valid {c['valid_complete']}, harness errors {c['harness_error']} (excluded from rates), pending {c['pending']}", ""]
    out += [f"Runs with at least one malformed (non-JSON) model reply: {_pct(rep['format_error_rate'])}", ""]
    out += ["## Success by agent × condition (pass@1 = c/n, Wilson 95% CI; pass^k averaged over tasks)", "",
            "| agent | cond | c/n | pass@1 | 95% CI | pass^3 | pass^5 | silent-fail | recovery | tool calls | median s | cost/success |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for a, conds in sorted(rep["summary"].items()):
        for cond, x in sorted(conds.items()):
            lo, hi = x["wilson"]
            cps = x["cost_per_success"]
            cps_s = "n/a" if cps is None else f"${cps:.4f}"
            out.append(f"| {a} | {cond} | {x['c']}/{x['n']} | {_pct(x['pass1'])} | {lo:.2f}–{hi:.2f} | {_pct(x['pass_hat_k'].get(3))} | "
                       f"{_pct(x['pass_hat_k'].get(5))} | {_pct(x['silent_failure_rate'])} | {_pct(x['recovery_rate'])} | "
                       f"{x['tool_calls_mean']:.1f} | {x['latency_median']:.2f} | "
                       f"{cps_s} |")
    out += _reliability_md(rep)
    if rep.get("evidence_timing"):
        out += ["", "## Evidence timing (F3): faulty value in the answer, by label", "",
                "Labels come from string matching and are unaudited unless stated.", ""]
        for a, cells in sorted(rep["evidence_timing"].items()):
            out.append(f"- **{a}**: " + ", ".join(f"{k} {v['adopted']}/{v['n']}" for k, v in sorted(cells.items())))
    out += ["", "## Failure / recovery labels", ""]
    for a, ls in sorted(rep["labels"].items()):
        out.append(f"- **{a}**: " + ", ".join(f"{k}={v}" for k, v in sorted(ls.items())))
    out += ["", "## Counterfactual confirmation (paired fault-off run, same agent/task/seed)", ""]
    for a, v in sorted(rep["intervention"].items()):
        out.append(f"- {a}: {v['confirmed']} of {v['evaluated']} fault-attributed runs INTERVENTION-CONFIRMED (1 control per seed)")
    out += ["", "## Paired agent comparison (exact McNemar on discordant pairs; exploratory)", ""]
    for p in rep["mcnemar"]:
        pv = "p not reported (deterministic test double: repeated seeds are not independent)" if e["synthetic"] else f"p={p['p']:.3f}"
        d = p.get("difference") or {}
        diff = (f"; second minus first {d['diff']:+.3f}, 95% task-resampled interval {d['ci'][0]:+.3f} to {d['ci'][1]:+.3f}"
                if d.get("diff") is not None else "")
        out.append(f"- {p['a']} vs {p['b']} ({p['outcome'].replace('_', ' ')}): {p['pairs']} pairs, {p['a_only']} only-first, "
                   f"{p['b_only']} only-second, {pv}{diff}")
    out += ["", "## Limitations", ""] + [f"- {l}" for l in rep["limitations"]]
    out += ["", "## Reproduce", "", f"`{rep['reproduce']}`", ""]
    return "\n".join(out)
