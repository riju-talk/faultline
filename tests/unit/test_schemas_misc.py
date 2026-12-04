import pytest
from pydantic import ValidationError

from app.schemas.agent import FinalAnswer
from app.schemas.event import Event, EventType
from app.schemas.fault import Condition


def test_condition_loud_quiet():
    assert Condition.F3.is_quiet and Condition.F4.is_quiet and Condition.F6.is_quiet
    assert Condition.F1.is_loud and Condition.F2.is_loud and Condition.F5.is_loud
    assert not Condition.C0.is_loud and not Condition.C0.is_quiet


def test_final_answer_confidence_bounds():
    FinalAnswer(answer="x", confidence=0.5)
    with pytest.raises(ValidationError):
        FinalAnswer(answer="x", confidence=1.5)


def test_event_defaults():
    e = Event(seq=0, run_id="r1", type=EventType.RUN_START)
    assert e.payload == {} and e.ts.tzinfo is not None
    with pytest.raises(ValidationError):
        Event(seq=-1, run_id="r1", type="run_start")
