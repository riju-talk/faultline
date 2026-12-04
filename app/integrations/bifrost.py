"""Bifrost LLM gateway client (OpenAI-compatible). Contract verified 2026-11-19, see docs/integrations.md."""
import time
from dataclasses import dataclass, field

import httpx


class BifrostError(Exception):
    def __init__(self, status: int, kind: str, message: str):
        super().__init__(f"Bifrost {status} {kind}: {message}")
        self.status, self.kind, self.message = status, kind, message


@dataclass
class LLMResult:
    content: str
    usage: dict = field(default_factory=dict)  # prompt_tokens/completion_tokens/total_tokens
    cost: float | None = None
    latency_ms: float = 0.0
    request_id: str | None = None
    model: str = ""


class BifrostClient:
    def __init__(self, base_url: str, api_key: str, model: str, timeout: float = 60.0,
                 transport: httpx.BaseTransport | None = None):
        if not base_url or not model:
            raise ValueError("BIFROST_BASE_URL and BIFROST_MODEL are required for live LLM calls")
        self.model = model
        self._key = api_key
        self._http = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout, transport=transport)

    def chat(self, messages: list[dict], *, request_id: str | None = None, metadata: dict | None = None,
             temperature: float = 0.0, max_tokens: int | None = None) -> LLMResult:
        headers = {"content-type": "application/json"}
        if self._key:
            headers["x-bf-vk"] = self._key
        if request_id:
            headers["x-request-id"] = request_id
        for k, v in (metadata or {}).items():
            headers[f"x-bf-lh-{k}"] = str(v)
        body: dict = {"model": self.model, "messages": messages, "temperature": temperature}
        if max_tokens:
            body["max_tokens"] = max_tokens
        t0 = time.perf_counter()
        try:
            r = self._http.post("/v1/chat/completions", json=body, headers=headers)
        except httpx.HTTPError as exc:
            raise BifrostError(0, "transport_error", type(exc).__name__) from exc
        wall = (time.perf_counter() - t0) * 1000
        if r.status_code != 200:
            try:
                j = r.json()
                kind = j.get("type") or (j.get("error") or {}).get("type") or "error"
                msg = (j.get("error") or {}).get("message", "") if isinstance(j.get("error"), dict) else str(j.get("error"))
            except ValueError:
                kind, msg = "error", r.text[:200]
            raise BifrostError(r.status_code, str(kind), msg[:300])
        try:
            j = r.json()
            content = j["choices"][0]["message"]["content"] or ""
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise BifrostError(200, "malformed_response", "missing choices[0].message.content") from exc
        usage = j.get("usage") or {}
        cost = usage.get("cost")
        if isinstance(cost, dict):
            cost = cost.get("total_cost")
        lat = (j.get("extra_fields") or {}).get("latency")
        return LLMResult(
            content=content,
            usage={k: usage.get(k, 0) for k in ("prompt_tokens", "completion_tokens", "total_tokens")},
            cost=float(cost) if cost is not None else None,
            latency_ms=float(lat) if lat is not None else wall,
            request_id=r.headers.get("x-bifrost-request-id") or request_id,
            model=j.get("model", self.model),
        )
