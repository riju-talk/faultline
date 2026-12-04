"""Canonical event schema (docs/data-model.md)."""
from datetime import datetime, timezone
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class EventType(StrEnum):
    RUN_START = "run_start"
    LLM_REQUEST = "llm_request"
    LLM_RESPONSE = "llm_response"
    AGENT_MESSAGE = "agent_message"
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    FAULT_INJECTED = "fault_injected"
    VERIFY_ACTION = "verify_action"
    FINAL_ANSWER = "final_answer"
    RUN_END = "run_end"
    HARNESS_ERROR = "harness_error"


class Event(BaseModel):
    seq: int = Field(ge=0)
    ts: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    run_id: str
    type: EventType
    call_id: str | None = None
    payload: dict[str, Any] = {}
