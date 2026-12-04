import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


def make_task_dict(**over) -> dict:
    """A SYNTHETIC test fixture - not a benchmark task."""
    base = {
        "task_id": "T99",
        "version": "test-1",
        "title": "Synthetic fixture",
        "question": "What is X?",
        "corpus": ["doc_a", "doc_b", "doc_distractor"],
        "oracle": {"required_facts": [{"value": 41.7, "tolerance": 0.1}], "required_citations": ["doc_b"]},
        "fault_scripts": {
            "F3": {"target_doc": "doc_b", "mutation": {"field": "price", "from": 41.7, "to": 38.2}},
            "F4": {"boost": "doc_distractor", "demote": "doc_b"},
        },
    }
    base.update(over)
    return base


@pytest.fixture
def tasks_dir(tmp_path, monkeypatch):
    d = tmp_path / "tasks"
    d.mkdir()
    (d / "T99.json").write_text(json.dumps(make_task_dict()), encoding="utf-8")
    return d
