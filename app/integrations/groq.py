"""Groq client (OpenAI-compatible). Contract checked 2026-12-04, see docs/integrations.md.

Provider rate limits are INFRASTRUCTURE, not part of the experiment: this client waits them out itself,
so an agent is never scored on them. If they persist, the run ends as a harness error and can be resumed.
"""
import time

import httpx

from app.integrations.bifrost import BifrostError, LLMResult

BASE_URL = "https://api.groq.com/openai/v1"


class GroqClient:
    def __init__(self, api_key: str, model: str, timeout: float = 90.0, transport: httpx.BaseTransport | None = None,
                 max_waits: int = 12, max_wait_s: float = 65.0, sleep=time.sleep):
        if not api_key:
            raise ValueError("GROQ_API_KEY is required for --llm groq")
        self.model = model
        self.max_waits, self.max_wait_s, self._sleep = max_waits, max_wait_s, sleep
        self._http = httpx.Client(base_url=BASE_URL, timeout=timeout, transport=transport,
                                  headers={"Authorization": f"Bearer {api_key}"})

    def chat(self, messages: list[dict], **_) -> LLMResult:
        body = {"model": self.model, "messages": messages, "temperature": 0,
                "response_format": {"type": "json_object"}}
        waited = 0
        while True:
            t0 = time.perf_counter()
            try:
                r = self._http.post("/chat/completions", json=body)
            except httpx.HTTPError as exc:
                raise BifrostError(0, "transport_error", type(exc).__name__) from exc
            latency = (time.perf_counter() - t0) * 1000
            if r.status_code in (429, 500, 502, 503) and waited < self.max_waits:
                try:
                    delay = float(r.headers.get("retry-after", ""))
                except ValueError:
                    delay = 2.0 * (waited + 1)
                if delay > self.max_wait_s:  # e.g. the daily quota is gone: stop, resume later
                    raise BifrostError(r.status_code, "quota_exhausted", f"retry-after {int(delay)}s")
                self._sleep(delay + 0.5)
                waited += 1
                continue
            break
        try:
            j = r.json()
        except ValueError as exc:
            raise BifrostError(r.status_code, "malformed_response", "not JSON") from exc
        if r.status_code != 200:
            err = j.get("error") or {}
            if err.get("code") == "json_validate_failed":  # the MODEL broke the format: score it, don't excuse it
                return LLMResult(content=str(err.get("failed_generation", ""))[:4000], latency_ms=latency, model=self.model)
            raise BifrostError(r.status_code, str(err.get("code") or err.get("type") or "error"), str(err.get("message", ""))[:300])
        try:
            content = j["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise BifrostError(200, "malformed_response", "missing choices[0].message.content") from exc
        usage = j.get("usage") or {}
        return LLMResult(content=content, latency_ms=latency, model=j.get("model", self.model),
                         usage={k: usage.get(k, 0) for k in ("prompt_tokens", "completion_tokens", "total_tokens")})
