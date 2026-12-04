"""SQLModel tables. Phase 1 core set; verdicts/judgments/metrics arrive with Phase 5."""
from datetime import datetime, timezone

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc)


class Experiment(SQLModel, table=True):
    __tablename__ = "experiments"
    id: str = Field(primary_key=True)
    name: str
    suite: str
    configuration: dict = Field(default_factory=dict, sa_column=Column(JSON))
    status: str = Field(default="created", index=True)  # created|running|complete|incomplete
    created_at: datetime = Field(default_factory=_now)
    completed_at: datetime | None = None


class TaskRow(SQLModel, table=True):
    __tablename__ = "tasks"
    id: str = Field(primary_key=True)  # e.g. T01
    version: str = Field(primary_key=True)
    title: str
    definition: dict = Field(default_factory=dict, sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=_now)


class Run(SQLModel, table=True):
    __tablename__ = "runs"
    id: str = Field(primary_key=True)
    experiment_id: str = Field(foreign_key="experiments.id", index=True)
    task_id: str = Field(index=True)
    agent_id: str = Field(index=True)
    condition: str = Field(index=True)
    seed: int
    cassette_id: str | None = None
    status: str = Field(default="pending", index=True)  # pending|running|complete|harness_error
    started_at: datetime | None = None
    completed_at: datetime | None = None
    final_answer: str | None = None
    success: bool | None = None
    failure_label: str | None = None
    metrics: dict = Field(default_factory=dict, sa_column=Column(JSON))


class EventRow(SQLModel, table=True):
    __tablename__ = "events"
    id: int | None = Field(default=None, primary_key=True)
    run_id: str = Field(foreign_key="runs.id", index=True)
    seq: int
    type: str
    ts: datetime
    call_id: str | None = None
    payload: dict = Field(default_factory=dict, sa_column=Column(JSON))


class FaultInjectionRow(SQLModel, table=True):
    __tablename__ = "fault_injections"
    id: int | None = Field(default=None, primary_key=True)
    run_id: str = Field(foreign_key="runs.id", index=True)
    fault_id: str
    seed: int
    call_index: int
    configuration: dict = Field(default_factory=dict, sa_column=Column(JSON))
    original_response_ref: str | None = None
    transformed_response_ref: str | None = None
