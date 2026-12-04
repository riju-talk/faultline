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
