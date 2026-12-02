import type {
  AuditLog,
  Candidate,
  HiringRubric,
  Interview,
  InterviewSlot,
  JDRevision,
  Job,
  OutreachDraft,
  PublicBookingInfo,
  PublicJob,
  SemanticCandidateHit,
  TelemetrySummary,
  TokenResponse,
  User,
} from '../types/api';

const API_BASE = import.meta.env.VITE_API_URL || '/api/v1';

const TOKEN_KEY = 'hiring_ai_token';

export function getAuthToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setAuthToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request<T>(path: string, options: RequestInit = {}, auth = true): Promise<T> {
  const headers = new Headers(options.headers);
  if (auth) {
    const token = getAuthToken();
    if (token) {
      headers.set('Authorization', `Bearer ${token}`);
    }
  }
  if (!(options.body instanceof FormData) && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json');
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || errBody.message || detail;
    } catch {
      // ignore parse failure
    }
    if (res.status === 401 && auth) {
      setAuthToken(null);
    }
    throw new Error(detail);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  // Auth
  login: (email: string, password: string) =>
    request<TokenResponse>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }, false),
  register: (email: string, full_name: string, password: string) =>
    request<TokenResponse>(
      '/auth/register',
      { method: 'POST', body: JSON.stringify({ email, full_name, password }) },
      false
    ),
  me: () => request<User>('/auth/me'),

  // Jobs
  listJobs: () => request<Job[]>('/jobs'),
  createJob: (data: { title: string; company_name: string; raw_requirements: string; blind_review_enabled?: boolean }) =>
    request<Job>('/jobs', { method: 'POST', body: JSON.stringify(data) }),
  getJob: (jobId: string) => request<Job>(`/jobs/${jobId}`),
  deleteJob: (jobId: string) => request<void>(`/jobs/${jobId}`, { method: 'DELETE' }),
  generateJD: (jobId: string) => request<Job>(`/jobs/${jobId}/generate-jd`, { method: 'POST' }),
  reviseJD: (jobId: string, instructions: string) =>
    request<Job>(`/jobs/${jobId}/revise-jd`, { method: 'POST', body: JSON.stringify({ instructions }) }),
  listRevisions: (jobId: string) => request<JDRevision[]>(`/jobs/${jobId}/revisions`),
  updateRubric: (jobId: string, rubric: HiringRubric, blind_review_enabled?: boolean) =>
    request<Job>(`/jobs/${jobId}/rubric`, {
      method: 'PATCH',
      body: JSON.stringify({ rubric, blind_review_enabled }),
    }),
  publishJob: (jobId: string) => request<Job>(`/jobs/${jobId}/publish`, { method: 'POST' }),
  postSocial: (jobId: string) => request<{ channel: string; published: boolean }>(`/jobs/${jobId}/post-social`, { method: 'POST' }),

  // Candidates
  listCandidates: (jobId: string) => request<Candidate[]>(`/jobs/${jobId}/candidates`),
  uploadResumes: (jobId: string, files: FileList | File[]) => {
    const form = new FormData();
    Array.from(files).forEach((f) => form.append('files', f));
    return request<Candidate[]>(`/jobs/${jobId}/candidates/upload`, { method: 'POST', body: form });
  },
  triggerEvaluation: (jobId: string, force = false) =>
    request<{ status: string; job_id: string; task_id: string; force: boolean }>(
      `/jobs/${jobId}/evaluate?force=${force ? 'true' : 'false'}`,
      { method: 'POST' }
    ),
  overrideDecision: (candidateId: string, decision: string, notes?: string) =>
    request<Candidate>(`/candidates/${candidateId}/decision`, {
      method: 'PATCH',
      body: JSON.stringify({ decision, notes }),
    }),
  searchCandidates: (jobId: string, q: string) =>
    request<SemanticCandidateHit[]>(`/jobs/${jobId}/candidates/search?q=${encodeURIComponent(q)}`),
  generateInterviewGuide: (candidateId: string) =>
    request<Candidate>(`/candidates/${candidateId}/interview-guide`, { method: 'POST' }),

  // Outbox (HITL)
  listOutbox: (jobId: string) => request<OutreachDraft[]>(`/jobs/${jobId}/outbox`),
  updateDraft: (draftId: string, subject: string, body_markdown: string) =>
    request<OutreachDraft>(`/outbox/${draftId}`, {
      method: 'PATCH',
      body: JSON.stringify({ subject, body_markdown }),
    }),
  approveAndSend: (draftId: string) =>
    request<OutreachDraft>(`/outbox/${draftId}/approve-and-send`, { method: 'POST' }),

  // Interviews
  listSlots: (jobId: string) => request<InterviewSlot[]>(`/jobs/${jobId}/slots`),
  createSlot: (
    jobId: string,
    payload: {
      interviewer_name: string;
      interviewer_email: string;
      start_time: string;
      end_time: string;
      timezone: string;
    }
  ) => request<InterviewSlot>(`/jobs/${jobId}/slots`, { method: 'POST', body: JSON.stringify(payload) }),
  listInterviews: (jobId: string) => request<Interview[]>(`/jobs/${jobId}/interviews`),
  inviteShortlisted: (jobId: string) =>
    request<Interview[]>(`/jobs/${jobId}/interviews/invite-shortlisted`, { method: 'POST' }),
  sendInterviewInvite: (interviewId: string) =>
    request<{ status: string; to_email: string; booking_url: string }>(
      `/interviews/${interviewId}/send-invite`,
      { method: 'POST' }
    ),

  // Telemetry & Audit
  getTelemetry: () => request<TelemetrySummary>('/telemetry/summary'),
  listAuditLogs: (limit = 25) => request<AuditLog[]>(`/telemetry/audit-logs?limit=${limit}`),

  // Public Candidate Portal
  getPublicJob: (slug: string) => request<PublicJob>(`/public/jobs/${slug}`, {}, false),
  applyToPublicJob: (slug: string, formData: FormData) =>
    request<{ status: string; application_id: string; job_title: string; company_name: string }>(
      `/public/jobs/${slug}/apply`,
      { method: 'POST', body: formData },
      false
    ),
  getBookingPage: (token: string) => request<PublicBookingInfo>(`/public/schedule/${token}`, {}, false),
  bookInterviewSlot: (token: string, slot_id: string) =>
    request<{
      status: string;
      start_time: string;
      end_time: string;
      timezone: string;
      meeting_link: string;
      ics_download_url: string;
    }>(`/public/schedule/${token}/book`, { method: 'POST', body: JSON.stringify({ slot_id }) }, false),
};
