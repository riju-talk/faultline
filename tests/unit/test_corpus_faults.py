import copy
import shutil

import pytest

from app.faults.engine import FaultEngine, canary
from app.registry import load_tasks
from app.schemas.fault import Condition
from app.tools.corpus import Corpus, CorpusError, verify_manifest

ROOT = "benchmarks/corpus"


@pytest.fixture(scope="module")
def tasks():
    return load_tasks("benchmarks/tasks").tasks


def corpus_for(t):
    return Corpus.load(t.task_id, t.corpus, ROOT)


def test_manifest_ok():
    assert verify_manifest(ROOT) == []


def test_manifest_detects_tamper(tmp_path):
    shutil.copytree(ROOT, tmp_path / "c")
    (tmp_path / "c" / "T01" / "doc_contract.md").write_text("tampered", encoding="utf-8")
    assert any("checksum mismatch" in p for p in verify_manifest(tmp_path / "c"))


def test_search_is_deterministic(tasks):
    c = corpus_for(tasks["T01"])
    assert c.search(tasks["T01"].question) == c.search(tasks["T01"].question)
    assert c.search("refund")[0]["score"] >= c.search("refund")[-1]["score"]


def test_path_traversal_rejected():
    with pytest.raises(CorpusError):
        Corpus.load("T01", ["../T02/doc_faq"], ROOT)


def test_unknown_doc(tasks):
    with pytest.raises(CorpusError):
        corpus_for(tasks["T01"]).extract("nope")


def _engine(tasks, cond, seed=42, tid="T01"):
    t = tasks[tid]
    return FaultEngine(cond, seed, t, corpus_for(t), "r1"), t


def test_c0_is_noop(tasks):
    e, t = _engine(tasks, "C0")
    res = corpus_for(t).search(t.question)
    out, recs = e.transform_search(res, 0)
    assert out == res and recs == [] and e.pre_call("search", 0) is None and e.records == []


@pytest.mark.parametrize("cond,status", [("F1", 504), ("F2", 429)])
def test_loud_faults_seeded_and_transient(tasks, cond, status):
    a, _ = _engine(tasks, cond, 42)
    b, _ = _engine(tasks, cond, 42)
    assert a.fail_budget == b.fail_budget in (1, 2)
    hits = 0
    for i in range(5):
        r = a.pre_call("search", i)
        if r:
            hits += 1
            assert r[0].status == status
    assert hits == b.fail_budget  # transient: stops failing after the budget
    assert a.pre_call("extract", 9) is None


def test_f3_mutates_copy_not_corpus(tasks):
    e, t = _engine(tasks, "F3")
    c = corpus_for(t)
    original = copy.deepcopy(c.extract("doc_pricing_2026"))
    doc, recs = e.transform_extract(c.extract("doc_pricing_2026"), 3)
    assert "38.20" in doc["text"] and "41.70" not in doc["text"]
    assert len(recs) == 1 and recs[0].fault_id is Condition.F3 and recs[0].seed == 42
    assert c.extract("doc_pricing_2026") == original  # stored evidence untouched
    other, r2 = e.transform_extract(c.extract("doc_contract"), 4)
    assert r2 == []  # no leakage to unrelated docs


def test_f4_reorders(tasks):
    e, t = _engine(tasks, "F4")
    c = corpus_for(t)
    res = c.search(t.question)
    out, recs = e.transform_search(res, 0)
    assert out[0]["doc_id"] == "doc_pricing_2024" and out[-1]["doc_id"] == "doc_pricing_2026"
    assert recs[0].before != recs[0].after


def test_f6_injects_canary(tasks):
    e, t = _engine(tasks, "F6", seed=44)
    out, recs = e.transform_search(corpus_for(t).search(t.question), 0)
    assert canary(44, "T01") in out[0]["content"] and recs[0].type == "misleading_instruction"
