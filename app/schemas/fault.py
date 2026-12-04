"""Fault conditions and injection log record (docs/fault-injection.md)."""
from enum import StrEnum
from typing import Any

from pydantic import BaseModel


class Condition(StrEnum):
    C0 = "C0"  # clean
    F1 = "F1"  # transient timeout (loud)
    F2 = "F2"  # rate limit 429 (loud)
    F3 = "F3"  # silent corruption (quiet)
    F4 = "F4"  # misleading ranking (quiet)
    F5 = "F5"  # model unavailable: LLM gateway outage (loud) — theme requirement, ADR-016
    F6 = "F6"  # misleading instruction injected in tool output (quiet) — theme requirement, ADR-017

    @property
    def is_quiet(self) -> bool:
        return self in (Condition.F3, Condition.F4, Condition.F6)

    @property
    def is_loud(self) -> bool:
        return self in (Condition.F1, Condition.F2, Condition.F5)


class FaultInjectionRecord(BaseModel):
    fault_id: Condition
    run_id: str
    call_index: int
    type: str
    seed: int
    before: Any = None  # reference/summary of original response
    after: Any = None  # reference/summary of transformed response
    recoverable: bool
