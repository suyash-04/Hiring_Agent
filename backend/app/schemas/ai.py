from typing import Literal

from pydantic import BaseModel, Field


class ParsedRequirements(BaseModel):
    seniority: str = Field(default="Mid-Level")
    experience_years: str = Field(default="2+ years")
    must_have_skills: list[str] = Field(default_factory=list)
    nice_to_have_skills: list[str] = Field(default_factory=list)
    location: str = Field(default="Remote / Hybrid")
    employment_type: str = Field(default="Full-time")
    compensation: str = Field(default="Competitive")
    responsibilities_summary: list[str] = Field(default_factory=list)


class RubricCriterion(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    weight: int = Field(..., ge=5, le=100, description="Weight percentage (all criteria sum to 100)")
    must_have: bool = Field(default=False)
    scoring_guide: str = Field(..., min_length=5, max_length=400)


class HiringRubric(BaseModel):
    criteria: list[RubricCriterion] = Field(..., min_length=1, max_length=10)
    shortlist_threshold: int = Field(default=75, ge=50, le=95)
    maybe_threshold: int = Field(default=55, ge=30, le=85)


class JDAuditResult(BaseModel):
    status: Literal["approved", "needs_revision"]
    quality_score: float = Field(..., ge=0, le=100)
    bias_flags: list[str] = Field(default_factory=list)
    feedback: str = Field(default="")
    rubric: HiringRubric


class CriterionScore(BaseModel):
    criterion_name: str
    weight: int = Field(..., ge=0, le=100)
    score: float = Field(..., ge=0, le=100)
    evidence_quotes: list[str] = Field(default_factory=list)
    rationale: str


class ResumeEvaluationResult(BaseModel):
    summary: str
    criterion_scores: list[CriterionScore]
    overall_score: float = Field(..., ge=0, le=100)
    semantic_similarity: float = Field(default=0.0, ge=0.0, le=1.0)
    decision: Literal["shortlist", "maybe", "reject"]
    strengths: list[str] = Field(default_factory=list)
    gaps: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    confidence: float = Field(..., ge=0.0, le=1.0)
    injection_attempt_detected: bool = Field(default=False)
    injection_evidence: list[str] = Field(default_factory=list)


class OutreachEmailDraft(BaseModel):
    subject: str
    body_markdown: str


class InterviewQuestion(BaseModel):
    category: Literal["claim_verification", "gap_probe", "system_design", "behavioral"]
    target_signal: str = Field(..., description="Specific resume claim or rubric gap being probed")
    question: str
    strong_answer_rubric: str = Field(..., description="What a strong candidate answer includes")
    red_flag_signal: str = Field(..., description="Warning sign in the candidate's response")


class InterviewGuideResult(BaseModel):
    candidate_focus_summary: str
    recommended_duration_minutes: int = Field(default=45, ge=15, le=120)
    questions: list[InterviewQuestion] = Field(..., min_length=3, max_length=8)
    closing_evaluation_checklist: list[str] = Field(default_factory=list)
