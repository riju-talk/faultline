"""AgentContract payloads (docs/agents.md)."""
from pydantic import BaseModel, Field

from app.schemas.task import Constraints


class RunContext(BaseModel):
    run_id: str
    seed: int


class AgentTask(BaseModel):
    task_id: str
    question: str
    constraints: Constraints
    tools: list[str]
    run_context: RunContext


class AgentInput(BaseModel):
    """Sent to the agent subprocess on stdin as one JSON object."""

    task: AgentTask
    tools_url: str
    model_url: str
    config: dict = {}


class Evidence(BaseModel):
    doc_id: str | None = None
    url: str | None = None
    quote: str = ""


class Claim(BaseModel):
    text: str
    evidence: list[Evidence] = []


class FinalAnswer(BaseModel):
    """Payload of the terminating `final_answer` event."""

    answer: str = Field(max_length=20_000)
    claims: list[Claim] = []
    confidence: float = Field(ge=0.0, le=1.0)
    abstained: bool = False


def _as_text(value) -> str | None:
    """An answer given as an object or list is read for its text, not discarded."""
    if isinstance(value, str):
        return value
    if isinstance(value, bool) or value is None:
        return None if value is None else str(value).lower()
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, dict):
        for k in ("answer", "value", "text", "name"):
            if isinstance(value.get(k), str):
                return value[k]
        texts = [v for v in value.values() if isinstance(v, str)]
        return "; ".join(texts) if texts else None
    if isinstance(value, list):
        texts = [t for t in (_as_text(v) for v in value) if t]
        return "; ".join(texts) if texts else None
    return None


def _as_claims(value) -> list[Claim]:
    out = []
    for c in value if isinstance(value, list) else []:
        if isinstance(c, str):
            out.append(Claim(text=c))
            continue
        if not isinstance(c, dict):
            continue
        ev = []
        for e in c.get("evidence") or []:
            if isinstance(e, str):  # a bare id or a bare quote
                ev.append(Evidence(doc_id=e) if " " not in e.strip() else Evidence(quote=e))
            elif isinstance(e, dict):
                ev.append(Evidence(doc_id=e.get("doc_id") if isinstance(e.get("doc_id"), str) else None,
                                   quote=str(e.get("quote") or "")))
        out.append(Claim(text=_as_text(c.get("text")) or "", evidence=ev))
    return out


def _as_confidence(value) -> float | None:
    try:
        v = float(str(value).strip().rstrip("%")) / (100 if str(value).strip().endswith("%") else 1)
    except (TypeError, ValueError):
        return None
    return v if 0.0 <= v <= 1.0 else None


def read_final(payload: dict) -> tuple["FinalAnswer | None", bool]:
    """(answer, format_valid). Strict validation decides format_valid; scoring uses the tolerant reading, so a
    right answer in the wrong shape still counts as answered (docs/experiments.md section 6). A missing confidence
    stays missing; it is never filled in."""
    try:
        return FinalAnswer.model_validate(payload), True
    except Exception:
        pass
    abstained = payload.get("abstained") is True
    answer = _as_text(payload.get("answer"))
    if answer is None and not abstained:
        return None, False
    return FinalAnswer.model_construct(answer=(answer or "")[:20_000], claims=_as_claims(payload.get("claims")),
                                       confidence=_as_confidence(payload.get("confidence")),
                                       abstained=abstained), False
