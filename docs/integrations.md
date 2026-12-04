# Integrations: Bifrost & Tavily

Both must be **genuinely integrated** into the running app, not only in diagrams or the README. Bifrost handles LLM inference; Tavily handles research retrieval. Both sit behind adapters so they are replaceable.

> **Status: UNVERIFIED.** Exact endpoints, auth, request/response formats and SDK behavior must be checked against current official docs (pin the version/snapshot) before implementation. Record findings below. Do not guess.

## Bifrost (primary) — LLM gateway

Use for: routing model requests, standardizing provider access, capturing request/response metadata, latency and token usage where available, centralized model config.

Requirements:
1. Use Bifrost's documented API.
2. Keep the LLM client behind an abstraction; no provider-specific logic scattered in the app.
3. Record model configuration with every experiment (model id, provider, temperature, sampling settings, prompt/template version, Bifrost config).
4. Record available usage and latency.
5. Handle gateway errors explicitly (distinguish harness errors from agent errors).

Env: `BIFROST_BASE_URL`, `BIFROST_API_KEY`, `BIFROST_MODEL`.

### Planned usage (v2; each item still needs doc verification)

1. All LLM traffic (agents, external adapter, judge) through one gateway; Claude served OpenAI-compatibly via the Anthropic provider.
2. Virtual Keys `vk-agents` (~$10) / `vk-judge` (~$15) with hard budgets → separated spend.
3. Per-request metadata + header capture (`experiment, agent, task, condition, seed, role`); custom request id `run_id:call_index` for trace correlation.
4. Custom pricing overrides → pinned price catalog → reproducible cost.
5. OTel export (stretch). Response `usage` is the authoritative stats source.
6. Demo shot: Bifrost dashboard beside FaultLine's.

### Verified contract — Bifrost (checked 2026-11-19 via docs.getbifrost.ai; pages carry no publication date; docs examples pin v2.4.0)

- Run: `npx -y @maximhq/bifrost` or `docker run -p 8080:8080 maximhq/bifrost`; default port **8080**; UI at http://localhost:8080.
- Endpoint: `POST {base}/v1/chat/completions`, OpenAI-shaped; model is `provider/model` (e.g. `openai/gpt-4o-mini`).
- Auth: virtual key via `x-bf-vk: sk-bf-*` (also `Authorization: Bearer sk-bf-*` only when gateway auth is disabled). Without a VK, requests pass without governance unless "enforce VKs" is on. Provider keys in config.json (`"value": "env.X"`) or UI.
- Correlation: `x-request-id` (returned as `x-bifrost-request-id`); `x-bf-lh-<name>` log metadata; `x-bf-dim-<name>` dimensions.
- Usage: body `usage.{prompt_tokens,completion_tokens,total_tokens}` and `usage.cost.total_cost`; `extra_fields.latency` (ms); headers `x-bifrost-upstream-latency-ms`.
- Budget exhausted: **HTTP 402**, `{"type":"budget_exceeded","status_code":402,"error":{"message":...}}`; rate limit **429** (`rate_limited|token_limited|request_limited`); missing VK 401 `virtual_key_required`; inactive/expired VK 403 `access_blocked`.
- Custom pricing: `POST /api/governance/pricing-overrides` / config `governance.pricing_overrides` (USD per token).
- Not verified: full response example JSON; which core release is current.

## Groq (direct) — checked 2026-12-04 via console.groq.com/docs

- `POST https://api.groq.com/openai/v1/chat/completions`, `Authorization: Bearer <key>`; OpenAI-shaped.
- Default model `openai/gpt-oss-20b` (production). The llama-3.x ids have passed their published shutdown date.
- JSON mode: `response_format: {"type": "json_object"}`; the prompt must ask for JSON.
- Rate limits listed for gpt-oss-20b: 30 RPM, 1K RPD, 8K TPM, 200K TPD (plan not stated on the page; check console settings).
- 429 carries `retry-after` (seconds). The client waits these out; a long wait ends the run as a harness error (`--resume` retries it).
- Not verified from docs: `usage` field names (OpenAI names assumed; check the first live response).

## Tavily (secondary) — research integration

Use for: searching sources, retrieving research results, supporting research tasks, recording URLs/titles/snippets/metadata.

Requirements:
1. Use the official SDK or documented API.
2. Behind a tool adapter.
3. Record requests and returned results; preserve source metadata.
4. Support live and replay modes.
5. Handle missing or malformed results.

Env: `TAVILY_API_KEY`.

### Verified contract — Tavily (checked 2026-11-19 via docs.tavily.com)

- SDK: `pip install tavily-python`; `TavilyClient` / `AsyncTavilyClient`. FaultLine uses the REST API via httpx (async-method usage unverified).
- `POST https://api.tavily.com/search`, `Authorization: Bearer tvly-...`; body `query` (required), `search_depth` (basic|advanced|fast|ultra-fast), `max_results` 0-20, `include_raw_content` (bool|markdown|text), `include_usage`. Response: `query, results[{title,url,content,score,raw_content?}], response_time, usage{credits}, request_id`.
- `POST https://api.tavily.com/extract`: body `urls` (1-20), `extract_depth` basic|advanced, `format`; response `results[{url,raw_content}], failed_results[{url,error}]`; HTTP 200 may carry failures — check both arrays.
- Credits: basic search 1, advanced search 2; extract 1 credit per 5 successful URLs (basic), 2 per 5 (advanced); failed extractions are free. Free tier 1,000 credits/month; pay-as-you-go $0.008/credit.
- Limits: 429 Too Many Requests (+`Retry-After`); free tier 100 RPM; also 401, 432 (key/plan limit), 433 (PayGo limit).
