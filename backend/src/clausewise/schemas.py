import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from clausewise.models import ContractStatus, Severity


class Schema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterIn(BaseModel):
    organization: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class OrganizationOut(Schema):
    id: uuid.UUID
    name: str


class UserOut(Schema):
    id: uuid.UUID
    name: str
    email: str
    organization: OrganizationOut


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ContractSummary(Schema):
    id: uuid.UUID
    title: str
    filename: str
    status: ContractStatus
    risk_score: int | None
    language: str | None
    error: str | None
    created_at: datetime
    analyzed_at: datetime | None
    finding_counts: dict[Severity, int] = Field(default_factory=dict)


class ClauseOut(Schema):
    id: uuid.UUID
    position: int
    heading: str
    text: str
    clause_type: str
    clause_label: str


class FindingOut(Schema):
    id: uuid.UUID
    clause_id: uuid.UUID | None
    rule: str
    severity: Severity
    title: str
    explanation: str
    recommendation: str
    evidence: str | None


class ContractDetail(ContractSummary):
    clauses: list[ClauseOut]
    findings: list[FindingOut]


class QuestionIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class CitationOut(BaseModel):
    clause_id: uuid.UUID
    contract_id: uuid.UUID
    heading: str


class AnswerOut(BaseModel):
    answer: str
    grounded: bool
    citations: list[CitationOut]


class SearchHitOut(BaseModel):
    clause_id: uuid.UUID
    contract_id: uuid.UUID
    contract_title: str
    heading: str
    clause_label: str
    snippet: str
    score: float
