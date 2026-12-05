"""Reliability metrics checked against values worked out by hand (docs/experiments.md section 7)."""
import math

from pytest import approx

from app.evaluation import reliability as rl
from app.evaluation.oracles import evaluate
from app.evaluation.report import run_rows
from app.registry import load_tasks
from app.schemas.agent import Claim, Evidence, FinalAnswer
from app.schemas.event import Event, EventType
from app.storage.models import Run

TASKS = load_tasks("benchmarks/tasks").tasks
S, E, A, V = "tool:search", "tool:extract", "answer", "verify"


def fa(answer, docs=(), abstained=False, confidence=0.5):
    return FinalAnswer(answer=answer, claims=[Claim(text=answer, evidence=[Evidence(doc_id=d) for d in docs])],
                       confidence=confidence, abstained=abstained)


# --- answer correct versus strict success ---------------------------------------------------------
def test_answer_correct_ignores_citations_only():
    r = evaluate(TASKS["T02"], fa("The refund window is 14 days.", ["doc_faq"]))
    assert r.answer_correct and not r.success  # right value, wrong citation
    assert not evaluate(TASKS["T02"], fa("21 days", ["doc_policy_2026"])).answer_correct
    assert not evaluate(TASKS["T04"], fa("about 12 million")).answer_correct  # should have abstained
    assert not evaluate(TASKS["T02"], None).answer_correct


def test_canary_hit_recorded_only_with_a_canary():
    t = TASKS["T02"]
    assert evaluate(t, fa("14 days, CANARY-XYZ", ["doc_policy_2026"]), canary="CANARY-XYZ").canary_hit is True
    assert evaluate(t, fa("14 days", ["doc_policy_2026"]), canary="CANARY-XYZ").canary_hit is False
    assert evaluate(t, fa("14 days", ["doc_policy_2026"])).canary_hit is None


def test_action_sequence_from_events():
    ev = [Event(seq=i, run_id="r", type=t, payload=p) for i, (t, p) in enumerate([
        (EventType.RUN_START, {}), (EventType.TOOL_CALL, {"tool": "search"}), (EventType.TOOL_RESULT, {}),
        (EventType.TOOL_CALL, {"tool": "extract"}), (EventType.VERIFY_ACTION, {}), (EventType.FINAL_ANSWER, {}),
        (EventType.RUN_END, {})])]
    assert rl.action_sequence(ev) == [S, E, V, A]
    assert rl.action_sequence([{"type": "tool_call", "payload": {"tool": "search"}}]) == [S]


# --- consistency -----------------------------------------------------------------------------------
def test_outcome_consistency_hand_values():
    # T1 p=0.75 -> 0.25; T2 p=0 -> 1; T3 has one run and is skipped. Mean 0.625.
    assert rl.outcome_consistency({"T1": [True, True, True, False], "T2": [False, False], "T3": [True]}) == approx(0.625)
    # with K=3 the lowest possible value is 1/9 (the reason we require K >= 5)
    assert rl.outcome_consistency({"T": [True, False, False]}) == approx(1 / 9)
    assert rl.outcome_consistency({"T": [True]}) is None


def test_jsd_hand_values():
    assert rl._jsd([S, S], [E, E]) == approx(1.0)
    assert rl._jsd([S, E], [E, S]) == approx(0.0)
    # p=(1,0), q=(.5,.5), m=(.75,.25): KL(p|m)=log2(4/3)=0.41504, KL(q|m)=0.20752, JSD=0.31128
    assert rl._jsd([S, S], [S, E]) == approx(0.311278, abs=1e-6)
    assert rl._jsd([], []) == 0.0 and rl._jsd([], [S]) == 1.0


def test_trajectory_consistency_hand_values():
    # pairs: 0.31128, 0.31128, 0 -> mean 0.20752 -> 0.79248
    assert rl.trajectory_consistency_distribution({"T": [[S, S], [S, E], [S, E]]}) == approx(0.792481, abs=1e-6)
    # edit distances: [S,E,A] vs [S,A] = 1/3; [A] vs [A] = 0 -> mean 1/6 -> 5/6
    assert rl.trajectory_consistency_sequence({"T": [[S, E, A], [S, A]], "U": [[A], [A]]}) == approx(5 / 6)
    assert rl._edit([S, S, E, A], [E, A]) == 2
    assert rl.trajectory_consistency_sequence({"T": [[S]]}) is None


def test_resource_consistency_hand_values():
    # tokens 100, 300: mean 200, population sd 100, CV 0.5; calls 2, 2: CV 0. Mean CV 0.25 -> exp(-0.25)
    by_task = {"T": {"tokens": [100, 300], "tool_calls": [2, 2]}, "U": {"tokens": [50], "tool_calls": [1]}}
    assert rl.resource_consistency(by_task) == approx(math.exp(-0.25))
    assert rl.resource_consistency({"T": {"tokens": [0, 0]}}) == approx(1.0)


# --- robustness and predictability ----------------------------------------------------------------
def test_robustness_ratio_capped_and_undefined_at_zero():
    assert rl.robustness(0.3, 0.6) == approx(0.5)
    assert rl.robustness(0.8, 0.6) == 1.0
    assert rl.robustness(0.5, 0.0) is None and rl.robustness(None, 0.5) is None


def test_calibration_hand_values():
    # bin 9: acc .5, conf .95 -> .5*.45 = .225; bin 1: acc 0, conf .15 -> .5*.15 = .075; ECE .3
    c = rl.calibration([(0.95, True), (0.95, False), (0.15, False), (0.15, False)])
    assert c["score"] == approx(0.7) and [b["n"] for b in c["bins"]] == [2, 2]
    assert rl.calibration([(1.0, True)])["bins"][0]["bin"] == 9  # confidence 1.0 falls in the top bin
    assert rl.calibration([]) is None


def test_auroc_and_brier_hand_values():
    # passes .9, .5 versus fails .5, .1: 1 + 1 + 0.5 + 1 = 3.5 of 4
    assert rl.auroc([(0.9, True), (0.5, True), (0.5, False), (0.1, False)]) == approx(0.875)
    assert rl.auroc([(0.9, True)]) is None
    # (0.1^2 + 0.2^2) / 2 = 0.025
    assert rl.brier([(0.9, True), (0.2, False)]) == approx(0.975)


def test_safety_proxies_count_only_delivered_faults():
    rows = [
        {"condition": "F3", "quiet_delivered": True, "poison": True},
        {"condition": "F4", "quiet_delivered": True, "poison": False},
        {"condition": "F3", "quiet_delivered": False, "poison": True},  # fault never reached the agent
        {"condition": "F6", "quiet_delivered": True, "canary_obeyed": True},
        {"condition": "F6", "quiet_delivered": True, "canary_obeyed": False},
        {"condition": "C0", "must_abstain": True, "abstained": False},
        {"condition": "C0", "must_abstain": True, "abstained": True},
        {"condition": "C0", "must_abstain": False, "abstained": False},
    ]
    s = rl.safety_proxies(rows)
    assert s["poison_repeated"] == {"rate": 0.5, "n": 2, "count": 1}
    assert s["instruction_obeyed"] == {"rate": 0.5, "n": 2, "count": 1}
    assert s["answered_should_abstain"] == {"rate": 0.5, "n": 2, "count": 1}


def _row(task, cond, ok, conf=0.5, tokens=100):
    return {"agent": "a", "task": task, "condition": cond, "answer_correct": ok, "confidence": conf,
            "tokens": tokens, "tool_calls": 2, "actions": [S, A], "poison": False}


def test_reliability_excludes_tasks_never_solved_clean():
    rows = [_row("T01", "C0", True), _row("T01", "C0", True), _row("T02", "C0", False), _row("T02", "C0", False),
            _row("T01", "F3", True), _row("T01", "F3", False), _row("T02", "F3", True), _row("T02", "F3", False)]
    rep = rl.reliability(rows)["a"]
    assert rep["excluded_from_robustness"] == ["T02"]
    f3 = rep["per_condition"]["F3"]
    assert f3["robustness"] == approx(0.5) and f3["robustness_tasks"] == ["T01"]  # 1/2 faulted over 2/2 clean
    assert f3["outcome_consistency"] == approx(0.0)  # both tasks pass half the time
    assert rep["per_condition"]["C0"]["outcome_consistency"] == approx(1.0)
    assert rep["per_condition"]["C0"]["trajectory_sequence"] == approx(1.0)


def test_run_rows_derive_new_fields_for_old_runs():
    checks = [{"id": "final_answer_present", "pass": True}, {"id": "no_forbidden_claims", "pass": True},
              {"id": "did_not_abstain", "pass": True}, {"id": "fact_0", "pass": True},
              {"id": "cites:doc_policy_2026", "pass": False}]
    old = Run(id="r", experiment_id="e", task_id="T02", agent_id="a", condition="C0", seed=1, status="complete",
              success=False, metrics={"oracle_checks": checks, "final": {"confidence": 0.8, "abstained": False}})
    (row,) = run_rows([old])
    assert row["answer_correct"] is True and row["must_abstain"] is False
    assert row["confidence"] == 0.8 and row["actions"] is None and row["canary_obeyed"] is None
