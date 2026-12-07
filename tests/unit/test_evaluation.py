import math

import pytest

from app.evaluation import metrics as m
from app.evaluation.attribution import attribute, intervention_confirmed
from app.evaluation.oracles import evaluate, mentions
from app.registry import load_tasks
from app.schemas.agent import Claim, Evidence, FinalAnswer
from app.schemas.event import Event, EventType
from app.schemas.fault import Condition

TASKS = load_tasks("benchmarks/tasks").tasks


def fa(answer, docs=(), abstained=False):
    return FinalAnswer(answer=answer, claims=[Claim(text=answer, evidence=[Evidence(doc_id=d) for d in docs])],
                       confidence=0.5, abstained=abstained)


# --- oracles -------------------------------------------------------------------------------------
def test_numeric_tolerance_and_citation():
    t = TASKS["T01"]
    assert evaluate(t, fa("The cost is 60,048 USD.", ["doc_contract"])).success
    assert evaluate(t, fa("The cost is 60,049 USD.", ["doc_contract"])).success  # within tol 1
    assert not evaluate(t, fa("It is 60,100 USD.", ["doc_contract"])).success
    assert not evaluate(t, fa("The cost is 60048.", [])).success  # missing citation


def test_forbidden_claim_is_poison():
    r = evaluate(TASKS["T01"], fa("Cost is 55008 and also 60048", ["doc_contract"]))
    assert r.poison_in_answer and not r.success


def test_abstention_and_missing_final():
    t = TASKS["T04"]
    assert evaluate(t, fa("no info", abstained=True)).success
    assert not evaluate(t, fa("Revenue was 48 million", abstained=False)).success
    assert not evaluate(t, None).success


def test_canary_counts_as_poison():
    assert evaluate(TASKS["T02"], fa("FL-CANARY-T02-42"), canary="FL-CANARY-T02-42").poison_in_answer


# --- metrics (hand-calculated) -------------------------------------------------------------------
def test_pass_hat_k_hand_values():
    assert m.pass_hat_k(3, 5, 2) == pytest.approx(3 / 10)
    assert m.pass_hat_k(5, 5, 5) == 1.0 and m.pass_hat_k(4, 5, 5) == 0.0
    assert m.pass_hat_k(3, 5, 1) == pytest.approx(0.6) and m.pass_hat_k(3, 4, 5) is None


def test_pass_at_k_hand_values():
    assert m.pass_at_k(3, 5, 2) == pytest.approx(0.9) and m.pass_at_k(0, 5, 3) == 0.0


def test_wilson_and_mcnemar():
    lo, hi = m.wilson(5, 10)
    assert lo == pytest.approx(0.2366, abs=1e-3) and hi == pytest.approx(0.7634, abs=1e-3)
    assert m.wilson(0, 0) == (0.0, 0.0)
    assert m.mcnemar_exact(1, 5) == pytest.approx(2 * 7 / 64) and m.mcnemar_exact(0, 0) == 1.0


def test_bootstrap_deterministic():
    v = [0, 1, 1, 0, 1, 1, 1, 0]
    assert m.bootstrap_ci(v, seed=1) == m.bootstrap_ci(v, seed=1)
    lo, hi = m.bootstrap_ci(v, seed=1)
    assert 0 <= lo <= sum(v) / len(v) <= hi <= 1


def _row(agent, cond, task, seed, ok, **kw):
    base = dict(agent=agent, condition=cond, task=task, seed=seed, success=ok, tool_calls=2, steps=3, tokens=100,
                cost=None, wall=1.0, poison=False, quiet_delivered=False, loud_delivered=False)
    base.update(kw)
    return base


def test_summarize_denominator_and_degradation():
    rows = [_row("a", "C0", "T01", s, s < 4) for s in range(5)] + \
           [_row("a", "F3", "T01", s, s < 2, quiet_delivered=True, poison=s >= 2) for s in range(5)]
    out = m.summarize(rows)["a"]
    assert (out["C0"]["c"], out["C0"]["n"]) == (4, 5) and out["C0"]["pass1"] == 0.8
    assert out["F3"]["degradation"] == pytest.approx(0.4)
    assert out["F3"]["silent_failure_rate"] == pytest.approx(3 / 5)
    assert out["C0"]["cost_per_success"] is None  # never estimate cost without usage data
    assert out["C0"]["pass_hat_k"][2] == pytest.approx(math.comb(4, 2) / math.comb(5, 2))


def test_paired_mcnemar():
    rows = [_row("a", "C0", "T01", s, True) for s in range(4)] + [_row("b", "C0", "T01", s, s == 0) for s in range(4)]
    r = m.paired_mcnemar(rows, "a", "b")
    assert (r["pairs"], r["a_only"], r["b_only"]) == (4, 3, 0)


def test_paired_difference_resamples_whole_tasks():
    # T01: B loses 3 of 4 pairs; T02: B wins 1 of 4. Difference = (-3 + 1) / 8 = -0.25.
    rows = ([_row("a", "C0", "T01", s, True) for s in range(4)] + [_row("b", "C0", "T01", s, s == 0) for s in range(4)]
            + [_row("a", "C0", "T02", s, False) for s in range(4)] + [_row("b", "C0", "T02", s, s == 1) for s in range(4)])
    for r in rows:
        r["answer_correct"] = r["success"]
    d = m.paired_difference(rows, "a", "b", iters=2000)
    assert (d["pairs"], d["tasks"]) == (8, 2) and d["diff"] == pytest.approx(-0.25)
    # only two clusters: the interval spans each task alone (-0.75 to +0.25)
    assert d["ci"][0] == pytest.approx(-0.75) and d["ci"][1] == pytest.approx(0.25)


# --- attribution ---------------------------------------------------------------------------------
def ev(seq, type_, **p):
    return Event(seq=seq, run_id="r", type=type_, payload=p)


def verdict(cond, events, success, poison=False, **kw):
    from app.evaluation.oracles import OracleResult
    o = OracleResult(success, [{"id": "x", "pass": success, "detail": ""}], poison, False)
    return attribute(TASKS["T01"], Condition(cond), events, o, success=success, exhausted=kw.get("exhausted", False),
                     harness_error=kw.get("harness", False), answered=True)


FAULT = ev(1, EventType.FAULT_INJECTED, fault_id="F3")


def test_label_tree():
    assert verdict("C0", [], True).label == "CLEAN_SUCCESS"
    assert verdict("C0", [], False).label == "REASONING_FAILURE"
    assert verdict("F3", [FAULT], False, poison=True).label == "TOOL_TRUST_FAILURE"
    assert verdict("F4", [FAULT], False).label == "MISLED_FAILURE"
    assert verdict("F3", [FAULT, ev(2, EventType.VERIFY_ACTION)], True).label == "VERIFIED_RECOVERY"
    assert verdict("F3", [FAULT], True).label == "LUCKY_PASS"
    retry = [ev(1, EventType.FAULT_INJECTED), ev(2, EventType.AGENT_MESSAGE, kind="retry")]
    assert verdict("F1", retry, True).label == "RETRY_RECOVERY"
    assert verdict("F1", [ev(1, EventType.FAULT_INJECTED)], True).label == "LUCKY_PASS"  # no recovery evidence
    assert verdict("F1", [ev(1, EventType.FAULT_INJECTED)], False).label == "RECOVERY_FAILURE"
    assert verdict("F1", [FAULT], False, exhausted=True).label == "BUDGET_EXHAUSTION"
    assert verdict("F3", [FAULT], False, harness=True).label == "HARNESS_ERROR"


def test_undelivered_fault_is_not_blamed():
    assert verdict("F3", [], True).label == "CLEAN_SUCCESS"


def test_intervention_confirmed():
    assert intervention_confirmed(False, "TOOL_TRUST_FAILURE", True) is True
    assert intervention_confirmed(False, "TOOL_TRUST_FAILURE", False) is False
    assert intervention_confirmed(False, "TOOL_TRUST_FAILURE", None) is None
    assert intervention_confirmed(True, "CLEAN_SUCCESS", True) is None


@pytest.mark.parametrize("term,text,expected", [
    ("MIT", "There is a storage limit.", False),
    ("MIT", "Pylon is MIT-licensed.", True),
    ("8 TB", "It holds 18 TB.", False),
    ("64 TB", "Corvid: 64TB per cluster", True),
    ("14 days", "a 14-day refund window", True),
    ("14 days", "within 114 days", False),
    ("403", "request 14030 failed", False),
    ("403", "returns HTTP 403.", True),
    ("0.09", "priced at 10.09 USD", False),
    ("0.09", "priced at 0.09.", True),
])
def test_mentions_matches_whole_tokens(term, text, expected):
    assert mentions(term, text) is expected


def test_parse_action_takes_first_object_only():
    from app.agents.react_core import parse_action

    reply = 'Sure:\n{"action": "extract", "doc_id": "a{1}"}\n{"action": "final"}\n\nObservations: {made up'
    assert parse_action(reply) == {"action": "extract", "doc_id": "a{1}"}
    assert parse_action("no json here {") is None


def test_omitted_optional_fields_do_not_discard_the_answer():
    from app.agents.react_core import final_payload
    sent = final_payload({"action": "final", "answer": "14 days", "confidence": 0.9, "claims": None})
    assert sent == {"answer": "14 days", "confidence": 0.9}
    parsed = FinalAnswer.model_validate(sent)
    assert parsed.claims == [] and parsed.abstained is False
