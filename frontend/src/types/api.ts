export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface RubricCriterion {
  name: string;
  weight: number;
  must_have: boolean;
  scoring_guide: string;
}

export interface HiringRubric {
  criteria: RubricCriterion[];
  shortlist_threshold: number;
  maybe_threshold: number;
}

export interface Job {
  id: string;
  slug: string;
  title: string;
  company_name: string;
  raw_requirements: string;
  parsed_requirements: Record<string, unknown> | null;
  jd_markdown: string;
  jd_version: number;
  rubric: HiringRubric | null;
  status: 'draft' | 'published' | 'closed';
  blind_review_enabled: boolean;
  social_posted: boolean;
  social_post_error?: string | null;
  candidate_count: number;
  shortlisted_count: number;
  created_at: string;
  updated_at: string;
}

export interface JDRevision {
  id: string;
  version: number;
  jd_markdown: string;
  feedback: string | null;
  quality_score: number | null;
  created_at: string;
}

export interface CriterionScore {
  criterion_name: string;
  weight: number;
  score: number;
  evidence_quotes: string[];
  rationale: string;
}

export interface EvaluationDetail {
  summary: string;
  criterion_scores: CriterionScore[];
  overall_score: number;
  semantic_similarity: number;
  decision: 'shortlist' | 'maybe' | 'reject';
  strengths: string[];
  gaps: string[];
  red_flags: string[];
  confidence: number;
  injection_attempt_detected: boolean;
  injection_evidence: string[];
}

export interface InterviewQuestion {
  category: 'claim_verification' | 'gap_probe' | 'system_design' | 'behavioral';
  target_signal: string;
  question: string;
  strong_answer_rubric: string;
  red_flag_signal: string;
}

export interface InterviewGuide {
  candidate_focus_summary: string;
  recommended_duration_minutes: number;
  questions: InterviewQuestion[];
  closing_evaluation_checklist: string[];
}

export interface Candidate {
  id: string;
  job_id: string;
  full_name: string;
  email: string;
  phone: string | null;
  source: string;
  resume_filename: string | null;
  stage: string;
  overall_score: number | null;
  semantic_similarity: number | null;
  evaluation_json: EvaluationDetail | null;
  evaluation_error: string | null;
  prompt_injection_flagged: boolean;
  recruiter_override_decision: string | null;
  recruiter_notes: string | null;
  interview_guide_json: InterviewGuide | null;
  created_at: string;
}

export interface SemanticCandidateHit {
  candidate: Candidate;
  query_similarity: number;
}

export interface AuditLog {
  id: string;
  actor_email: string;
  action: string;
  entity_type: string;
  entity_id: string;
  details: Record<string, unknown> | null;
  created_at: string;
}

export interface OutreachDraft {
  id: string;
  job_id: string;
  candidate_id: string;
  email_type: string;
  to_email: string;
  subject: string;
  body_markdown: string;
  status: 'pending_approval' | 'approved' | 'sent' | 'failed';
  sent_at: string | null;
  error_message: string | null;
  created_at: string;
}

export interface InterviewSlot {
  id: string;
  job_id: string;
  interviewer_name: string;
  interviewer_email: string;
  start_time: string;
  end_time: string;
  timezone: string;
  is_booked: boolean;
}

export interface Interview {
  id: string;
  job_id: string;
  candidate_id: string;
  candidate_name: string | null;
  candidate_email: string | null;
  slot_id: string | null;
  booking_token: string;
  booking_url: string | null;
  interviewer_email: string | null;
  start_time: string | null;
  end_time: string | null;
  timezone: string;
  meeting_link: string | null;
  status: string;
  created_at: string;
}

export interface TelemetrySummary {
  total_jobs: number;
  total_candidates: number;
  shortlisted_candidates: number;
  scheduled_interviews: number;
  total_llm_calls: number;
  total_tokens: number;
  total_cost_usd: number;
  avg_latency_ms: number;
  by_workflow: Array<{
    workflow_name: string;
    calls: number;
    tokens: number;
    cost_usd: number;
    avg_latency_ms: number;
  }>;
}

export interface PublicJob {
  slug: string;
  title: string;
  company_name: string;
  jd_markdown: string;
  status: string;
}

export interface PublicBookingInfo {
  interview_id: string;
  status: string;
  job_title: string;
  company_name: string;
  candidate_name: string;
  scheduled_start: string | null;
  scheduled_end: string | null;
  timezone: string;
  meeting_link: string | null;
  available_slots: InterviewSlot[];
}
