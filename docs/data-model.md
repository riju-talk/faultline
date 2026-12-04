# Data Model: Events, Database, API

## Events

Every run emits a structured, deterministically ordered event stream.

Types: `run_start`, `llm_request`, `llm_response`, `agent_message`, `tool_call`, `tool_result`, `fault_injected`, `verify_action`, `final_answer`, `run_end`, `harness_error`.

```json
{
  "event_id": "event-001", "run_id": "run-001", "sequence": 1,
  "timestamp": "2026-11-19T10:00:00Z", "event_type": "tool_call",
  "agent_id": "baseline_react", "task_id": "T01",
  "payload": {"tool": "research_search", "request": {"query": "Example question"}}
}
```

v2 canonical shape: `{seq, ts, run_id, type, call_id, payload}`; `llm_response` payload carries `usage`. Bifrost spans join via request id `run_id:call_index`. Additional tables from v2: `verdicts` (attribution + evidence links + `intervention_confirmed`), `judgments` (judge prompt/response archive), `metrics`; `faults` = `fault_injections`.

Requirements: unique run and event ids; sequence numbers; deterministic ordering within a run; preserve request/response metadata; record fault transforms, errors, timeouts; store final evaluation; traces inspectable post-run. **No API keys/credentials or unnecessary sensitive data in logs.**

## SQLite tables

| Table | Key fields |
|---|---|
| experiments | id, name, suite, configuration, status, created_at, completed_at |
| runs | id, experiment_id, task_id, agent_id, condition, seed, cassette_id, status, started_at, completed_at, final_answer, success, failure_label, metrics_json |
| events | id, run_id, sequence, event_type, timestamp, payload_json |
| tasks | id, version, title, definition_json, created_at |
| agents | id, name, version, strategy, configuration_json |
| cassettes | id, task_id, tool_name, request_json, response_json, checksum, recorded_at |
| evaluations | id, run_id, task_success, groundedness, citation_validity, evaluation_json |
| fault_injections | id, run_id, fault_type, seed, configuration_json, original_response_reference, transformed_response_reference |

Index experiment id, run id, task id, agent id, condition. Keep migrations manageable; keep persistence behind repositories so PostgreSQL can follow.

## REST API (Pydantic schemas, proper status codes, no internal exception/credential leakage)

```http
POST /api/experiments            GET /api/experiments
GET  /api/experiments/{id}       POST /api/experiments/{id}/start
GET  /api/experiments/{id}/results
GET  /api/experiments/{id}/report
GET  /api/runs/{run_id}          GET /api/runs/{run_id}/events
GET  /api/runs/{run_id}/evaluation
GET  /api/tasks                  GET /api/tasks/{task_id}
POST /api/tasks/validate
GET  /api/agents                 GET /api/agents/{agent_id}
GET  /api/cassettes              POST /api/cassettes/validate
```

Plus a health endpoint (Phase 1).
