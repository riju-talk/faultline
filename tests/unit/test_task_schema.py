import json

import pytest
from pydantic import ValidationError

from app.registry import load_tasks
from app.schemas.task import Task
from tests.conftest import make_task_dict


def test_valid_task_parses():
    t = Task.model_validate(make_task_dict())
    assert t.task_id == "T99" and t.constraints.max_steps == 12


@pytest.mark.parametrize("bad_id", ["T1", "X01", "T001"])
def test_task_id_pattern(bad_id):
    with pytest.raises(ValidationError):
        Task.model_validate(make_task_dict(task_id=bad_id))


def test_abstain_with_facts_rejected():
    with pytest.raises(ValidationError):
        Task.model_validate(make_task_dict(oracle={"must_abstain": True, "required_facts": [{"value": 1}]}))


def test_empty_oracle_rejected():
    with pytest.raises(ValidationError):
        Task.model_validate(make_task_dict(oracle={}))


def test_abstention_task_ok():
    Task.model_validate(make_task_dict(oracle={"must_abstain": True}, fault_scripts={}))


def test_fault_script_must_reference_corpus():
    d = make_task_dict(fault_scripts={"F4": {"boost": "ghost", "demote": "doc_b"}})
    with pytest.raises(ValidationError):
        Task.model_validate(d)


def test_required_citation_must_be_in_corpus():
    with pytest.raises(ValidationError):
        Task.model_validate(make_task_dict(oracle={"required_facts": [{"value": 1}], "required_citations": ["ghost"]}))


def test_tolerance_requires_numeric():
    with pytest.raises(ValidationError):
        Task.model_validate(make_task_dict(oracle={"required_facts": [{"value": "x", "tolerance": 0.1}]}))


def test_unknown_fault_script_key_rejected():
    with pytest.raises(ValidationError):
        Task.model_validate(make_task_dict(fault_scripts={"F9": {}}))


def test_registry_loads_valid(tasks_dir):
    r = load_tasks(tasks_dir)
    assert r.ok and "T99" in r.tasks


def test_registry_reports_bad_json_and_name_mismatch(tasks_dir):
    (tasks_dir / "T01.json").write_text("{not json", encoding="utf-8")
    (tasks_dir / "T02.json").write_text(json.dumps(make_task_dict(task_id="T03")), encoding="utf-8")
    r = load_tasks(tasks_dir)
    assert not r.ok
    assert set(r.errors) == {"T01.json", "T02.json"}
    assert "T99" in r.tasks


def test_registry_missing_dir(tmp_path):
    assert not load_tasks(tmp_path / "nope").ok
