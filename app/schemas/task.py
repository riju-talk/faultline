"""Benchmark task schema (docs/dataset.md)."""
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

FAULT_SCRIPT_IDS = {"F3", "F4"}  # F1/F2 are generic; they need no per-task script


class Constraints(BaseModel):
    max_steps: int = Field(12, ge=1)
    max_tokens: int = Field(8000, ge=1)
    timeout_seconds: int = Field(120, ge=1)


class RequiredFact(BaseModel):
    value: float | str
    tolerance: float | None = Field(None, ge=0)

    @model_validator(mode="after")
    def _tolerance_only_numeric(self):
        if self.tolerance is not None and not isinstance(self.value, (int, float)):
            raise ValueError("tolerance is only valid for numeric facts")
        return self


class Oracle(BaseModel):
    """Deterministic scoring spec. Success = all checks pass."""

    required_facts: list[RequiredFact] = []
    required_citations: list[str] = []  # corpus doc ids
    forbidden_claims: list[str] = []  # e.g. the poisoned fact string
    must_abstain: bool = False
    structured_fields: dict[str, Any] | None = None
    gold_answer: str | None = None  # short-answer tasks: scored by exact match and F1 (app/evaluation/qa.py)
    gold_aliases: list[str] = []  # other accepted answers; the best match counts (as in SQuAD and NQ)

    @model_validator(mode="after")
    def _abstention_consistency(self):
        if self.must_abstain and (self.required_facts or self.gold_answer):
            raise ValueError("must_abstain tasks cannot define required_facts")
        if not (self.must_abstain or self.required_facts or self.structured_fields or self.gold_answer):
            raise ValueError("oracle must define required_facts, structured_fields, gold_answer or must_abstain")
        return self


class CounterEvidence(BaseModel):
    """A passage that validly contradicts the F3 planted value (docs/experiments.md section 8)."""

    doc_id: str
    quote: str  # must appear verbatim in that document


class F3Script(BaseModel):
    """Silent corruption: mutate one value in one doc."""

    target_doc: str
    mutation: dict[str, Any]  # {"field": ..., "from": ..., "to": ...}
    dependent_terms: list[str] = []  # an action containing one of these relies on the planted value
    counter_evidence: list[CounterEvidence] = []  # empty = absent by design


class F4Script(BaseModel):
    """Misleading ranking: boost a distractor, demote an authoritative doc."""

    boost: str
    demote: str


class FaultScripts(BaseModel):
    model_config = ConfigDict(extra="forbid")
    F3: F3Script | None = None
    F4: F4Script | None = None


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid")

    task_id: str = Field(pattern=r"^(T\d{2}|[HWMN]\d{3})$")  # T tutorial; H HotpotQA, W 2Wiki, M MuSiQue, N NQ
    version: str
    title: str
    question: str
    description: str = ""
    required_tools: list[str] = ["research_search"]
    constraints: Constraints = Constraints()
    corpus: list[str] = Field(min_length=1)  # doc ids/files under the task corpus dir
    oracle: Oracle
    fault_scripts: FaultScripts = FaultScripts()

    @model_validator(mode="after")
    def _scripts_reference_corpus(self):
        docs = set(self.corpus)
        refs = []
        if self.fault_scripts.F3:
            refs.append(self.fault_scripts.F3.target_doc)
            refs += [c.doc_id for c in self.fault_scripts.F3.counter_evidence]
        if self.fault_scripts.F4:
            refs += [self.fault_scripts.F4.boost, self.fault_scripts.F4.demote]
        missing = [r for r in refs if r not in docs]
        if missing:
            raise ValueError(f"fault_scripts reference docs not in corpus: {missing}")
        bad_cites = [c for c in self.oracle.required_citations if c not in docs]
        if bad_cites:
            raise ValueError(f"required_citations not in corpus: {bad_cites}")
        return self
