"""Short-answer scoring and the tolerant reading of final answers (docs/experiments.md section 6)."""
import pytest

from app.evaluation.oracles import evaluate
from app.evaluation.qa import exact_match, f1, normalize
from app.registry import load_tasks
from app.schemas.agent import read_final


@pytest.mark.parametrize("text,norm", [
    ("The Lancia Delta!", "lancia delta"),
    ("  An   apple, a pear ", "apple pear"),
    ("27,000", "27000"),
])
def test_normalize_matches_the_official_rules(text, norm):
    assert normalize(text) == norm


def test_exact_match_and_f1_hand_worked():
    assert exact_match("the 1997 season", "1997 Season.")
    assert not exact_match("1997", "June 1997")
    # pred tokens {june, 1997}, gold {1997}: precision 1/2, recall 1 -> F1 2/3
    assert f1("June 1997", "1997") == pytest.approx(2 / 3)
    assert f1("1998", "1997") == 0.0
    assert f1("yes", "no") == 0.0 and f1("yes", "Yes.") == 1.0


def test_valid_answer_reads_as_format_valid():
    final, ok = read_final({"answer": "1997", "claims": [], "confidence": 0.8, "abstained": False})
    assert ok and final.answer == "1997" and final.confidence == 0.8


@pytest.mark.parametrize("payload,answer", [
    ({"answer": {"value": "1997"}, "confidence": 0.5}, "1997"),          # object instead of text
    ({"answer": ["1997"]}, "1997"),                                       # list, confidence missing
    ({"answer": 1997, "confidence": "80%"}, "1997"),                     # number, confidence as text
    ({"answer": "1997", "claims": ["it was 1997"], "confidence": 0.5}, "1997"),  # claim as a bare string
])
def test_wrong_shape_is_still_read_but_not_format_valid(payload, answer):
    final, ok = read_final(payload)
    assert not ok and final is not None and final.answer == answer


def test_missing_confidence_stays_missing():
    final, ok = read_final({"answer": "1997"})
    assert not ok and final.confidence is None
    assert read_final({"answer": "1997", "confidence": "80%"})[0].confidence == pytest.approx(0.8)


def test_no_answer_is_no_answer():
    assert read_final({"claims": []}) == (None, False)
    final, ok = read_final({"abstained": True})
    assert final is not None and final.abstained and not ok


def test_gold_answer_task_scores_em_and_f1():
    task = load_tasks("benchmarks/tasks").tasks["H003"]
    gold = task.oracle.gold_answer
    right = evaluate(task, read_final({"answer": gold, "confidence": 0.9})[0])
    assert right.answer_correct and right.em and right.f1 == 1.0
    planted = task.fault_scripts.F3.mutation["to"]
    wrong = evaluate(task, read_final({"answer": planted, "confidence": 0.9})[0])
    assert not wrong.answer_correct and wrong.poison_in_answer and wrong.em is False
    none = evaluate(task, None)
    assert none.em is False and none.f1 == 0.0
