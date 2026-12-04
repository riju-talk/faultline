import json

import httpx
import pytest

from app.integrations.bifrost import BifrostError
from app.integrations.groq import GroqClient


def client(handler, slept=None):
    return GroqClient("gsk_SECRET", "openai/gpt-oss-20b", transport=httpx.MockTransport(handler),
                      sleep=(slept.append if slept is not None else (lambda _: None)))


OK = {"choices": [{"message": {"content": "{}"}}], "usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3}}


def test_request_shape_and_rate_limit_is_waited_out():
    seen, slept = [], []

    def h(req):
        seen.append(req)
        return httpx.Response(429, headers={"retry-after": "7"}, json={}) if len(seen) == 1 else httpx.Response(200, json=OK)

    r = client(h, slept).chat([{"role": "user", "content": "JSON"}])
    assert r.usage["total_tokens"] == 3 and slept == [7.5] and r.cost is None
    assert str(seen[0].url) == "https://api.groq.com/openai/v1/chat/completions"
    assert seen[0].headers["authorization"] == "Bearer gsk_SECRET"
    assert json.loads(seen[0].content)["response_format"] == {"type": "json_object"}


def test_exhausted_quota_is_an_error_without_leaking_the_key():
    with pytest.raises(BifrostError) as ei:
        client(lambda r: httpx.Response(429, headers={"retry-after": "3600"}, json={})).chat([])
    assert ei.value.kind == "quota_exhausted" and "SECRET" not in str(ei.value)


def test_model_format_failure_is_returned_for_scoring():
    body = {"error": {"code": "json_validate_failed", "failed_generation": "not json"}}
    assert client(lambda r: httpx.Response(400, json=body)).chat([]).content == "not json"


def test_key_required():
    with pytest.raises(ValueError):
        GroqClient("", "m")
