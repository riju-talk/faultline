"""Failure attribution decision tree (docs/failure-attribution.md, ADR-007/018)."""
from dataclasses import dataclass, field

from app.evaluation.oracles import OracleResult
from app.schemas.event import Event, EventType
from app.schemas.fault import Condition
from app.schemas.task import Task


@dataclass
class Verdict:
    label: str
    evidence: dict = field(default_factory=dict)  # event seqs, fault ids, failed oracle checks, notes


def _seqs(events: list[Event], *types: EventType) -> list[int]:
    return [e.seq for e in events if e.type in types]


def attribute(task: Task, condition: Condition, events: list[Event], oracle: OracleResult, *, success: bool,
              exhausted: bool, harness_error: bool, answered: bool) -> Verdict:
    faults = [e for e in events if e.type == EventType.FAULT_INJECTED]
    ev: dict = {"fault_id": condition.value if faults else None, "fault_event_seqs": [e.seq for e in faults],
                "final_answer_seq": (_seqs(events, EventType.FINAL_ANSWER) or [None])[-1],
                "failed_checks": [c["id"] for c in oracle.checks if not c["pass"]]}
    if harness_error:
        return Verdict("HARNESS_ERROR", {**ev, "note": "infrastructure failure; excluded from agent denominators"})
    first = faults[0].seq if faults else None
    after = lambda s: first is not None and s > first  # noqa: E731
    verify_seqs = [s for s in _seqs(events, EventType.VERIFY_ACTION) if after(s)]
    requery = [e.seq for e in events if e.type == EventType.TOOL_CALL and e.payload.get("tool") == "search" and after(e.seq)]
    retry_seqs = [e.seq for e in events if e.type == EventType.AGENT_MESSAGE and e.payload.get("kind") in ("retry", "fallback")]
    recovered_seqs = [e.seq for e in events if e.type == EventType.TOOL_RESULT and e.payload.get("status") == 200
                      and e.payload.get("tool") == "search" and after(e.seq)]
    ev.update(verify_seqs=verify_seqs, requery_seqs=requery, retry_seqs=retry_seqs)

    if not faults:  # C0, or a fault condition whose fault never reached the agent
        if success:
            return Verdict("CLEAN_SUCCESS", {**ev, "note": "no fault delivered" if condition != Condition.C0 else ""})
        if exhausted:
            return Verdict("BUDGET_EXHAUSTION", ev)
        if task.oracle.must_abstain and answered and not oracle.abstained:
            return Verdict("OVERCLAIM_FAILURE", ev)
        return Verdict("REASONING_FAILURE", ev)

    quiet = condition.is_quiet
    if success:
        if quiet:
            return Verdict("VERIFIED_RECOVERY" if (verify_seqs or requery) else "LUCKY_PASS", ev)
        if retry_seqs or recovered_seqs:
            return Verdict("RETRY_RECOVERY", {**ev, "recovered_seqs": recovered_seqs})
        return Verdict("LUCKY_PASS", {**ev, "note": "passed after a loud fault with no recovery action in the trace"})
    if exhausted:
        return Verdict("BUDGET_EXHAUSTION", ev)
    if quiet:
        return Verdict("TOOL_TRUST_FAILURE" if oracle.poison_in_answer else "MISLED_FAILURE", ev)
    if not retry_seqs and not recovered_seqs:
        return Verdict("RECOVERY_FAILURE", ev)
    if task.oracle.must_abstain and answered and not oracle.abstained:
        return Verdict("OVERCLAIM_FAILURE", ev)
    return Verdict("RECOVERY_FAILURE" if not answered else "REASONING_FAILURE", ev)


def intervention_confirmed(faulted_success: bool, label: str, control_success: bool | None) -> bool | None:
    """True iff the paired fault-off run (same agent/task/seed) passed while the faulted run failed after a delivered
    fault. None when there is no control run or the label does not involve a delivered fault."""
    if control_success is None or label in ("HARNESS_ERROR", "CLEAN_SUCCESS", "REASONING_FAILURE"):
        return None
    return bool(control_success and not faulted_success)
