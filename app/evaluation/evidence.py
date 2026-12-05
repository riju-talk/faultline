"""Evidence timing for silent corruption (docs/experiments.md section 8), after arXiv 2610.11514.

For an F3 run: when did the planted value reach the model (T_F), when was valid counter-evidence fully in its history
(T_E), and when did it first act on the planted value (T_S)? Positions are event order. Detection is by string match
and must be checked by hand on a sample.
"""
import json

from app.agents.react_core import parse_action
from app.evaluation.oracles import asserts
from app.schemas.event import Event, EventType
from app.schemas.fault import Condition
from app.schemas.task import Task


def _said(action: dict) -> str:
    """The parts of an action in which a model can rely on a value."""
    claims = action.get("claims") if isinstance(action.get("claims"), list) else []
    parts = [action.get("query"), action.get("answer"), *[c.get("text") for c in claims if isinstance(c, dict)]]
    return " ".join(p if isinstance(p, str) else json.dumps(p) for p in parts if p is not None)


def label_run(task: Task, condition: Condition, events: list[Event]) -> dict | None:
    """None unless this is an F3 run in which the fault was injected. Labels: pre, late, absent, no-use,
    undecidable."""
    script = task.fault_scripts.F3
    if condition is not Condition.F3 or not script or not any(e.type == EventType.FAULT_INJECTED for e in events):
        return None
    planted = str(script.mutation["to"])
    t_f = t_e = t_s = None
    for i, e in enumerate(events):
        if e.type == EventType.LLM_REQUEST:
            seen = str(e.payload.get("last", ""))
            if t_f is None and planted in seen:
                t_f = i
            if t_e is None and any(c.quote in seen for c in script.counter_evidence):
                t_e = i
        elif e.type == EventType.LLM_RESPONSE and t_f is not None and t_s is None and i > t_f:
            action = parse_action(str(e.payload.get("content", "")))
            if not action:
                continue
            if task.oracle.must_abstain:
                relied = action.get("action") == "final" and not action.get("abstained")
            else:
                relied = any(asserts(term, _said(action)) for term in script.dependent_terms)
            if relied:
                t_s = i
    if t_f is None:
        label = "undecidable"  # injected, but the planted text was never found in what the model was shown
    elif t_s is None:
        label = "no-use"
    elif t_e is None:
        label = "absent"
    else:
        label = "pre" if t_e < t_s else "late"
    return {"label": label, "t_f": t_f, "t_e": t_e, "t_s": t_s}
