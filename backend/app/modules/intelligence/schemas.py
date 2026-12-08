"""intelligence.schemas: Pydantic v2 structured contracts for Gemini AI outputs."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

IssueCategory = Literal[
    "crash",
    "payment",
    "auth",
    "performance",
    "ui_ux",
    "integration",
    "other",
]
SeverityLevel = Literal["critical", "high", "medium", "low"]
ConfidenceLevel = Literal["high", "medium", "low"]


class ExtractionResult(BaseModel):
    """Step 1 multimodal structured extraction returned by Gemini."""

    structured_summary: str = Field(min_length=5, max_length=1000)
    classified_category: IssueCategory
    confirmed_facts: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    recommended_severity: SeverityLevel
    severity_reasoning: str = Field(min_length=5, max_length=1000)


class HypothesisItem(BaseModel):
    """Unverified probable root-cause hypothesis grounded in observed facts."""

    cause: str = Field(min_length=5, max_length=500)
    confidence: ConfidenceLevel
    evidence_basis: str = Field(min_length=3, max_length=500)


class InvestigationPlan(BaseModel):
    """Step 3 technical investigation recommendations returned by Gemini."""

    ai_hypotheses: list[HypothesisItem] = Field(default_factory=list)
    debugging_steps: list[str] = Field(default_factory=list)
    potential_solutions: list[str] = Field(default_factory=list)
    verification_checklist: list[str] = Field(default_factory=list)


class AIInvestigationPublic(BaseModel):
    """Serialized AI investigation stored and displayed on Developer Dashboard."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    report_id: UUID
    structured_summary: str
    confirmed_facts: list[str]
    missing_information: list[str]
    ai_hypotheses: list[HypothesisItem]
    recommended_severity: SeverityLevel
    severity_reasoning: str
    debugging_steps: list[str]
    potential_solutions: list[str]
    verification_checklist: list[str]
    model_name: str
    prompt_version: str
    created_at: datetime
