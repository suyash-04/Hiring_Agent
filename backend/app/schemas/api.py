from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from backend.app.schemas.ai import HiringRubric


class RegisterRequest(BaseModel):
    email: EmailStr
    full_name: str = Field(..., min_length=2, max_length=120)
    password: str = Field(..., min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: EmailStr
    full_name: str
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class JobCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=160)
    company_name: str = Field(..., min_length=2, max_length=160)
    raw_requirements: str = Field(..., min_length=5)
    blind_review_enabled: bool = False


class JobReviseRequest(BaseModel):
    instructions: str = Field(..., min_length=3, max_length=2000)


class JobUpdateRubric(BaseModel):
    rubric: HiringRubric
    blind_review_enabled: bool | None = None


class JDRevisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    version: int
    jd_markdown: str
    feedback: str | None = None
    quality_score: float | None = None
    created_at: datetime


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    slug: str
    title: str
    company_name: str
    raw_requirements: str
    parsed_requirements: dict[str, Any] | None = None
    jd_markdown: str
    jd_version: int
    rubric: dict[str, Any] | None = None
    status: str
    blind_review_enabled: bool
    social_posted: bool
    social_post_error: str | None = None
    candidate_count: int = 0
    shortlisted_count: int = 0
    created_at: datetime
    updated_at: datetime


class PublicJobOut(BaseModel):
    slug: str
    title: str
    company_name: str
    jd_markdown: str
    status: str


class CandidateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    job_id: str
    full_name: str
    email: str
    phone: str | None = None
    source: str
    resume_filename: str | None = None
    stage: str
    overall_score: float | None = None
    semantic_similarity: float | None = None
    evaluation_json: dict[str, Any] | None = None
    evaluation_error: str | None = None
    prompt_injection_flagged: bool
    recruiter_override_decision: str | None = None
    recruiter_notes: str | None = None
    interview_guide_json: dict[str, Any] | None = None
    created_at: datetime


class SemanticCandidateHit(BaseModel):
    candidate: CandidateOut
    query_similarity: float


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    actor_email: str
    action: str
    entity_type: str
    entity_id: str
    details: dict[str, Any] | None = None
    created_at: datetime


class CandidateDecisionUpdate(BaseModel):
    decision: Literal["shortlisted", "maybe", "rejected", "hired"]
    notes: str | None = Field(default=None, max_length=2000)


class OutreachDraftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    job_id: str
    candidate_id: str
    email_type: str
    to_email: str
    subject: str
    body_markdown: str
    status: str
    sent_at: datetime | None = None
    error_message: str | None = None
    created_at: datetime


class OutreachDraftUpdate(BaseModel):
    subject: str = Field(..., min_length=2, max_length=255)
    body_markdown: str = Field(..., min_length=5)


class InterviewSlotCreate(BaseModel):
    interviewer_name: str = Field(..., min_length=2, max_length=120)
    interviewer_email: EmailStr
    start_time: datetime
    end_time: datetime
    timezone: str = "UTC"


class InterviewSlotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    job_id: str
    interviewer_name: str
    interviewer_email: str
    start_time: datetime
    end_time: datetime
    timezone: str
    is_booked: bool


class InterviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    job_id: str
    candidate_id: str
    candidate_name: str | None = None
    candidate_email: str | None = None
    slot_id: str | None = None
    booking_token: str
    booking_url: str | None = None
    interviewer_email: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    timezone: str
    meeting_link: str | None = None
    status: str
    created_at: datetime


class InterviewBookRequest(BaseModel):
    slot_id: str


class TelemetrySummaryOut(BaseModel):
    total_jobs: int
    total_candidates: int
    shortlisted_candidates: int
    scheduled_interviews: int
    total_llm_calls: int
    total_tokens: int
    total_cost_usd: float
    avg_latency_ms: float
    by_workflow: list[dict[str, Any]]
