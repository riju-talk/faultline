"""Metrics (docs/experiments.md). Harness-error runs MUST be excluded before calling (valid runs only)."""
import math
import random
import statistics
from collections import defaultdict


def wilson(c: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = c / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, centre - half), min(1.0, centre + half))


def pass_hat_k(c: int, n: int, k: int) -> float | None:
    """pass^k = C(c,k)/C(n,k): P(all k sampled trials succeed). None if n < k."""
    if n < k:
        return None
    return math.comb(c, k) / math.comb(n, k)


def pass_at_k(c: int, n: int, k: int) -> float | None:
    """pass@k = 1 - C(n-c,k)/C(n,k): P(at least one of k succeeds). Secondary metric."""
    if n < k:
        return None
    return 1.0 - math.comb(n - c, k) / math.comb(n, k)


def bootstrap_ci(values: list[float], stat=statistics.fmean, iters: int = 10_000, seed: int = 0,
                 alpha: float = 0.05) -> tuple[float, float] | None:
    if not values:
        return None
    rng = random.Random(seed)
    n = len(values)
    s = sorted(stat([values[rng.randrange(n)] for _ in range(n)]) for _ in range(iters))
    return (s[int(alpha / 2 * iters)], s[int((1 - alpha / 2) * iters) - 1])


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value from discordant counts b, c."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def percentile(xs: list[float], q: float) -> float | None:
    if not xs:
        return None
    s = sorted(xs)
    return s[min(len(s) - 1, math.ceil(q * len(s)) - 1)]


def summarize_cell(rows: list[dict], ks=(1, 2, 3, 4, 5)) -> dict:
    """rows: valid runs for one (agent, condition). Returns counts, pass@1+CI, pass^k averaged over tasks."""
    n = len(rows)
    c = sum(1 for r in rows if r["success"])
    by_task: dict[str, list[bool]] = defaultdict(list)
    for r in rows:
        by_task[r["task"]].append(r["success"])
    phk = {}
    for k in ks:
        vals = [pass_hat_k(sum(v), len(v), k) for v in by_task.values()]
        vals = [x for x in vals if x is not None]
        phk[k] = statistics.fmean(vals) if vals else None
    cost = [r["cost"] for r in rows if r.get("cost") is not None]
    succ = c
    quiet = [r for r in rows if r.get("quiet_delivered")]
    loud = [r for r in rows if r.get("loud_delivered")]
    return {
        "n": n, "c": c,
        "pass1": c / n if n else None,
        "wilson": wilson(c, n),
        "pass_hat_k": phk,
        "pass_at_k5": statistics.fmean([x for x in (pass_at_k(sum(v), len(v), 5) for v in by_task.values()) if x is not None] or [0]) if by_task else None,
        "tool_calls_mean": statistics.fmean([r["tool_calls"] for r in rows]) if rows else None,
        "steps_mean": statistics.fmean([r["steps"] for r in rows]) if rows else None,
        "tokens_mean": statistics.fmean([r["tokens"] for r in rows]) if rows else None,
        "latency_median": statistics.median([r["wall"] for r in rows]) if rows else None,
        "latency_p95": percentile([r["wall"] for r in rows], 0.95),
        "cost_total": sum(cost) if cost else None,
        "cost_per_success": (sum(cost) / succ) if cost and succ else None,
        "silent_failure_rate": (sum(1 for r in quiet if r["poison"]) / len(quiet)) if quiet else None,
        "quiet_n": len(quiet),
        "recovery_rate": (sum(1 for r in loud if r["success"]) / len(loud)) if loud else None,
        "loud_n": len(loud),
    }


def summarize(rows: list[dict]) -> dict:
    """{agent: {condition: cell}} from VALID rows only."""
    out: dict = defaultdict(dict)
    groups: dict = defaultdict(list)
    for r in rows:
        groups[(r["agent"], r["condition"])].append(r)
    for (a, cond), rs in groups.items():
        out[a][cond] = summarize_cell(rs)
    for a, conds in out.items():
        clean = conds.get("C0")
        for cond, cell in conds.items():
            cell["degradation"] = (clean["pass1"] - cell["pass1"]) if clean and cond != "C0" and clean["pass1"] is not None and cell["pass1"] is not None else None
    return dict(out)


def _pairs(rows: list[dict], agent_a: str, agent_b: str, outcome: str) -> list[tuple[str, bool, bool]]:
    """(task, A outcome, B outcome) for runs paired on model, task, condition and seed."""
    key = lambda r: (r.get("model"), r["task"], r["condition"], r["seed"])  # noqa: E731
    idx = {key(r): bool(r[outcome]) for r in rows if r["agent"] == agent_a}
    return [(r["task"], idx[key(r)], bool(r[outcome])) for r in rows if r["agent"] == agent_b and key(r) in idx]


def paired_mcnemar(rows: list[dict], agent_a: str, agent_b: str, outcome: str = "success") -> dict:
    """Exact McNemar on paired runs. a_only = A right and B wrong; b_only = the reverse."""
    pairs = _pairs(rows, agent_a, agent_b, outcome)
    b = sum(1 for _, x, y in pairs if x and not y)
    c = sum(1 for _, x, y in pairs if y and not x)
    return {"a": agent_a, "b": agent_b, "outcome": outcome, "pairs": len(pairs), "a_only": b, "b_only": c,
            "p": mcnemar_exact(b, c)}


def paired_difference(rows: list[dict], agent_a: str, agent_b: str, outcome: str = "answer_correct",
                      iters: int = 5_000, seed: int = 0) -> dict:
    """Accuracy of B minus accuracy of A on paired runs, with a 95% interval from resampling whole tasks.
    Runs of one task are correlated, so tasks, not runs, are the unit that is resampled."""
    pairs = _pairs(rows, agent_a, agent_b, outcome)
    if not pairs:
        return {"a": agent_a, "b": agent_b, "outcome": outcome, "pairs": 0, "tasks": 0, "diff": None, "ci": None}
    by_task: dict[str, list[int]] = {}
    for task, x, y in pairs:
        by_task.setdefault(task, []).append(int(y) - int(x))
    tasks = sorted(by_task)
    diff = sum(sum(v) for v in by_task.values()) / len(pairs)
    rng = random.Random(seed)
    draws = []
    for _ in range(iters):
        pick = [by_task[tasks[rng.randrange(len(tasks))]] for _ in tasks]
        n = sum(len(v) for v in pick)
        draws.append(sum(sum(v) for v in pick) / n)
    draws.sort()
    return {"a": agent_a, "b": agent_b, "outcome": outcome, "pairs": len(pairs), "tasks": len(tasks), "diff": diff,
            "ci": (draws[int(0.025 * iters)], draws[int(0.975 * iters) - 1])}
