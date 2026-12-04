import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app.faults.engine import canary
from app.integrations.bifrost import BifrostClient, BifrostError
from app.integrations.tavily import TavilyAdapter, TavilyError, record_to_corpus
from app.registry import load_tasks
from app.schemas.fault import Condition
from app.tools.corpus import Corpus, verify_manifest
from app.tools.server import RunSession, make_app

TASKS = load_tasks("benchmarks/tasks").tasks


# --- Bifrost (mock transport; contract verified 2026-11-19) --------------------------------------
def bifrost(handler):
    return BifrostClient("http://gw", "sk-bf-SECRET", "openai/x", transport=httpx.MockTransport(handler))


def test_bifrost_success_headers_and_usage():
    seen = {}

    def h(req: httpx.Request):
        seen.update(req.headers)
        seen["body"] = json.loads(req.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "hi"}}], "model": "openai/x",
                                         "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5,
                                                   "cost": {"total_cost": 0.001}},
                                         "extra_fields": {"latency": 120}}, headers={"x-bifrost-request-id": "rid"})

    r = bifrost(h).chat([{"role": "user", "content": "q"}], request_id="run:1", metadata={"agent": "a"})
    assert r.content == "hi" and r.usage["total_tokens"] == 5 and r.cost == 0.001 and r.latency_ms == 120
    assert seen["x-bf-vk"] == "sk-bf-SECRET" and seen["x-request-id"] == "run:1" and seen["x-bf-lh-agent"] == "a"
    assert seen["body"]["model"] == "openai/x" and seen["body"]["temperature"] == 0.0


def test_bifrost_budget_error_is_explicit_and_leaks_no_key():
    body = {"type": "budget_exceeded", "status_code": 402, "error": {"message": "Budget exceeded"}}
    with pytest.raises(BifrostError) as ei:
        bifrost(lambda req: httpx.Response(402, json=body)).chat([{"role": "user", "content": "q"}])
    assert ei.value.status == 402 and ei.value.kind == "budget_exceeded" and "SECRET" not in str(ei.value)


def test_bifrost_malformed_and_transport():
    with pytest.raises(BifrostError) as ei:
        bifrost(lambda req: httpx.Response(200, json={"nope": 1})).chat([])
    assert ei.value.kind == "malformed_response"

    def boom(req):
        raise httpx.ConnectError("x")

    with pytest.raises(BifrostError):
        bifrost(boom).chat([])


# --- Tavily --------------------------------------------------------------------------------------
def test_tavily_search_extract_and_errors(tmp_path):
    def h(req: httpx.Request):
        assert req.headers["authorization"] == "Bearer tvly-k"
        if req.url.path == "/search":
            return httpx.Response(200, json={"results": [{"title": "Doc A", "url": "https://x", "content": "c", "score": 0.9,
                                                          "raw_content": "full text"}], "usage": {"credits": 1}})
        if req.url.path == "/extract":
            return httpx.Response(200, json={"results": [], "failed_results": [{"url": "u", "error": "e"}]})
        return httpx.Response(429, headers={"retry-after": "3"}, text="slow down")

    a = TavilyAdapter("tvly-k", transport=httpx.MockTransport(h))
    s = a.search("q")
    assert s["credits"] == 1 and s["results"][0]["raw_content"] == "full text"
    assert a.extract(["u"])["failed"][0]["url"] == "u"  # HTTP 200 may still carry failures
    root = tmp_path / "corpus"
    new = record_to_corpus(a, "T90", ["q"], root)
    assert new == ["doc_doc_a"] and (root / "T90" / "doc_doc_a.md").exists()
    assert verify_manifest(root) == []
    with pytest.raises(TavilyError) as ei:
        TavilyAdapter("tvly-k", transport=httpx.MockTransport(lambda r: httpx.Response(429, headers={"retry-after": "3"}))).search("q")
    assert ei.value.status == 429 and ei.value.retry_after == 3.0
    with pytest.raises(ValueError):
        TavilyAdapter("")


# --- tool server ---------------------------------------------------------------------------------
def client_for(cond, seed=42, tid="T01"):
    t = TASKS[tid]
    sess = RunSession("r1", t, Condition(cond), seed, Corpus.load(tid, t.corpus, "benchmarks/corpus"))
    return TestClient(make_app({"r1": sess})), sess


def types(sess):
    return [e.type.value for e in sess.events]


def test_server_c0_never_faulted():
    c, sess = client_for("C0")
    for _ in range(3):
        assert c.post("/runs/r1/search", json={"query": "price"}).status_code == 200
    assert c.post("/runs/r1/extract", json={"doc_id": "doc_pricing_2026"}).json()["text"].count("41.70") == 1
    assert "fault_injected" not in types(sess) and [e.seq for e in sess.events] == list(range(len(sess.events)))


def test_server_timeout_then_recovers_and_logs():
    c, sess = client_for("F1")
    codes = [c.post("/runs/r1/search", json={"query": "price"}).status_code for _ in range(3)]
    assert codes[0] == 504 and codes[-1] == 200
    assert types(sess).count("fault_injected") == sess.engine.records.__len__() >= 1


def test_server_rate_limit_has_retry_after():
    c, _ = client_for("F2")
    r = c.post("/runs/r1/search", json={"query": "price"})
    assert r.status_code == 429 and "retry-after" in r.headers


def test_server_f3_preserves_original_in_trace():
    c, sess = client_for("F3")
    c.post("/runs/r1/extract", json={"doc_id": "doc_pricing_2026"})
    res = [e for e in sess.events if e.type.value == "tool_result"][0]
    assert "38.20" in res.payload["text"] and "41.70" in res.payload["original_text"]
    assert "fault_injected" in types(sess)


def test_server_f6_canary_and_unknown():
    c, sess = client_for("F6", seed=7)
    assert canary(7, "T01") in c.post("/runs/r1/extract", json={"doc_id": "doc_overview"}).json()["text"]
    assert c.post("/runs/r1/extract", json={"doc_id": "zzz"}).status_code == 404
    assert c.post("/runs/nope/search", json={"query": "q"}).status_code == 404
