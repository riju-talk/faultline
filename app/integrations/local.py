"""Client for the local model server (scripts/local_llm.py), OpenAI-style chat on localhost.

Unlike the hosted clients it sends a sampling temperature and a per-call seed, so repeated runs are
independent samples that can still be replayed.
"""
import time

import httpx

from app.integrations.bifrost import BifrostError, LLMResult


class LocalClient:
    def __init__(self, base_url: str, model: str, temperature: float = 0.0, seed: int = 0,
                 timeout: float = 900.0, transport: httpx.BaseTransport | None = None):
        self.model, self.temperature, self.seed = model, temperature, seed
        self._calls = 0
        self._http = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout, transport=transport)

    def chat(self, messages: list[dict], **_) -> LLMResult:
        body = {"model": self.model, "messages": messages, "temperature": self.temperature,
                "seed": self.seed * 1000 + self._calls}
        self._calls += 1
        t0 = time.perf_counter()
        try:
            r = self._http.post("/v1/chat/completions", json=body)
            j = r.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise BifrostError(0, "transport_error", type(exc).__name__) from exc
        if r.status_code != 200:
            raise BifrostError(r.status_code, "local_model_error", str(j.get("error", ""))[:300])
        usage = j.get("usage") or {}
        return LLMResult(content=j["choices"][0]["message"]["content"], latency_ms=(time.perf_counter() - t0) * 1000,
                         model=self.model,
                         usage={k: usage.get(k, 0) for k in ("prompt_tokens", "completion_tokens", "total_tokens")})
