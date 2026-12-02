import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import ReactMarkdown from 'react-markdown';
import {
  AlertTriangle,
  ArrowLeft,
  Brain,
  Calendar,
  CheckCircle2,
  Columns2,
  Copy,
  Edit3,
  ExternalLink,
  FileText,
  Loader2,
  Mail,
  MessageSquareQuote,
  RefreshCw,
  Search,
  Send,
  Share2,
  ShieldAlert,
  Sparkles,
  Upload,
  Users,
} from 'lucide-react';
import { api } from '../lib/api';
import type { Candidate, HiringRubric, OutreachDraft } from '../types/api';
import RubricEditorCard from '../components/RubricEditorCard';
import CompareCandidatesModal from '../components/CompareCandidatesModal';

type TabKey = 'jd' | 'candidates' | 'outbox' | 'interviews';
type BannerState = { kind: 'info' | 'success' | 'error'; text: string } | null;

export default function JobWorkspacePage() {
  const { jobId = '' } = useParams();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<TabKey>('jd');
  const [revisePrompt, setRevisePrompt] = useState('');
  const [selectedCandidateId, setSelectedCandidateId] = useState<string | null>(null);
  const [banner, setBanner] = useState<BannerState>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [activeSearch, setActiveSearch] = useState('');
  const [compareIds, setCompareIds] = useState<string[]>([]);
  const [showCompare, setShowCompare] = useState(false);

  // Interview slot form
  const [interviewerName, setInterviewerName] = useState('Engineering Manager');
  const [interviewerEmail, setInterviewerEmail] = useState('em@hiringai.dev');
  const [slotStart, setSlotStart] = useState('');
  const [slotEnd, setSlotEnd] = useState('');

  const { data: job, isLoading } = useQuery({
    queryKey: ['job', jobId],
    queryFn: () => api.getJob(jobId),
    enabled: Boolean(jobId),
  });

  const { data: revisions = [] } = useQuery({
    queryKey: ['revisions', jobId],
    queryFn: () => api.listRevisions(jobId),
    enabled: Boolean(jobId),
  });

  const { data: candidates = [] } = useQuery({
    queryKey: ['candidates', jobId],
    queryFn: () => api.listCandidates(jobId),
    enabled: Boolean(jobId),
    refetchInterval: (query) => {
      const list = query.state.data ?? [];
      return list.some((c) => c.stage === 'screening') ? 1500 : 4000;
    },
  });

  const isScreeningActive = candidates.some((c) => c.stage === 'screening');
  const unscreenedCount = candidates.filter((c) => c.overall_score === null).length;

  const { data: outbox = [] } = useQuery({
    queryKey: ['outbox', jobId],
    queryFn: () => api.listOutbox(jobId),
    enabled: Boolean(jobId),
    refetchInterval: isScreeningActive ? 2000 : 6000,
  });

  const { data: slots = [] } = useQuery({
    queryKey: ['slots', jobId],
    queryFn: () => api.listSlots(jobId),
    enabled: Boolean(jobId),
  });

  const { data: interviews = [] } = useQuery({
    queryKey: ['interviews', jobId],
    queryFn: () => api.listInterviews(jobId),
    enabled: Boolean(jobId),
  });

  const { data: searchHits = [], isFetching: searching } = useQuery({
    queryKey: ['candidate-search', jobId, activeSearch],
    queryFn: () => api.searchCandidates(jobId, activeSearch),
    enabled: Boolean(jobId && activeSearch.trim().length >= 2),
  });

  const rubricMutation = useMutation({
    mutationFn: ({ rubric, blind }: { rubric: HiringRubric; blind: boolean }) =>
      api.updateRubric(jobId, rubric, blind),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['job', jobId] });
      setBanner({ kind: 'success', text: 'Hiring rubric & blind-review settings saved.' });
    },
    onError: (err) => {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Failed to save rubric',
      });
    },
  });

  const interviewGuideMutation = useMutation({
    mutationFn: (candidateId: string) => api.generateInterviewGuide(candidateId),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ['candidates', jobId] });
      setBanner({
        kind: 'success',
        text: `Generated tailored AI Interview Copilot guide for ${updated.full_name}.`,
      });
    },
    onError: (err) => {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Failed to generate interview guide',
      });
    },
  });

  const generateMutation = useMutation({
    mutationFn: () => api.generateJD(jobId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['job', jobId] });
      queryClient.invalidateQueries({ queryKey: ['revisions', jobId] });
      setBanner({ kind: 'success', text: 'JD and weighted Hiring Rubric regenerated.' });
    },
    onError: (err) => {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Failed to generate JD',
      });
    },
  });

  const reviseMutation = useMutation({
    mutationFn: () => api.reviseJD(jobId, revisePrompt),
    onSuccess: () => {
      setRevisePrompt('');
      queryClient.invalidateQueries({ queryKey: ['job', jobId] });
      queryClient.invalidateQueries({ queryKey: ['revisions', jobId] });
      setBanner({ kind: 'success', text: 'JD revised with your instructions.' });
    },
    onError: (err) => {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Failed to revise JD',
      });
    },
  });

  const publishMutation = useMutation({
    mutationFn: () => api.publishJob(jobId),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ['job', jobId] });
      if (updated.social_post_error) {
        setBanner({
          kind: 'error',
          text: `Job published to portal, but Facebook auto-post failed: ${updated.social_post_error}`,
        });
      } else if (updated.social_posted) {
        setBanner({
          kind: 'success',
          text: 'Job published and automatically posted to your Facebook page!',
        });
      } else {
        setBanner({ kind: 'success', text: 'Job published! Public application portal is now live.' });
      }
    },
  });

  const socialMutation = useMutation({
    mutationFn: () => api.postSocial(jobId),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['job', jobId] });
      setBanner({ kind: 'success', text: `Published job announcement via ${res.channel}.` });
    },
    onError: (err) => {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Facebook post failed',
      });
    },
  });

  const uploadMutation = useMutation({
    mutationFn: (files: FileList) => api.uploadResumes(jobId, files),
    onSuccess: (added) => {
      queryClient.invalidateQueries({ queryKey: ['candidates', jobId] });
      queryClient.invalidateQueries({ queryKey: ['job', jobId] });
      setBanner({ kind: 'success', text: `Uploaded ${added.length} resume(s).` });
    },
    onError: (err) => {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Resume upload failed',
      });
    },
  });

  const evaluateMutation = useMutation({
    mutationFn: (force: boolean) => api.triggerEvaluation(jobId, force),
    onSuccess: (_res, force) => {
      queryClient.invalidateQueries({ queryKey: ['candidates', jobId] });
      queryClient.invalidateQueries({ queryKey: ['outbox', jobId] });
      setBanner({
        kind: 'info',
        text: force
          ? 'Re-screening all candidates in background (recruiter overrides will be preserved)...'
          : 'AI screening started for unscreened candidates — scores & Outbox drafts will update live.',
      });
    },
    onError: (err) => {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Failed to start screening',
      });
    },
  });

  const decisionMutation = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: string }) =>
      api.overrideDecision(id, decision),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ['candidates', jobId] });
      queryClient.invalidateQueries({ queryKey: ['outbox', jobId] });
      queryClient.invalidateQueries({ queryKey: ['job', jobId] });
      setBanner({
        kind: 'success',
        text: `Updated ${updated.full_name} to "${updated.stage}" and synced HITL Outbox.`,
      });
    },
    onError: (err) => {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Failed to update decision',
      });
    },
  });

  const updateDraftMutation = useMutation({
    mutationFn: ({ id, subject, body }: { id: string; subject: string; body: string }) =>
      api.updateDraft(id, subject, body),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['outbox', jobId] });
      setBanner({ kind: 'success', text: 'Outbox draft saved.' });
    },
  });

  const approveSendMutation = useMutation({
    mutationFn: (draftId: string) => api.approveAndSend(draftId),
    onSuccess: (draft) => {
      queryClient.invalidateQueries({ queryKey: ['outbox', jobId] });
      if (draft.status === 'sent') {
        setBanner({ kind: 'success', text: `Email successfully sent to ${draft.to_email}.` });
      } else {
        setBanner({
          kind: 'error',
          text: `Email delivery failed for ${draft.to_email}: ${draft.error_message || 'Unknown error'}`,
        });
      }
    },
    onError: (err) => {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Failed to send email',
      });
    },
  });

  const createSlotMutation = useMutation({
    mutationFn: () =>
      api.createSlot(jobId, {
        interviewer_name: interviewerName,
        interviewer_email: interviewerEmail,
        start_time: new Date(slotStart).toISOString(),
        end_time: new Date(slotEnd).toISOString(),
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || 'UTC',
      }),
    onSuccess: () => {
      setSlotStart('');
      setSlotEnd('');
      queryClient.invalidateQueries({ queryKey: ['slots', jobId] });
    },
  });

  const inviteMutation = useMutation({
    mutationFn: () => api.inviteShortlisted(jobId),
    onSuccess: (created) => {
      queryClient.invalidateQueries({ queryKey: ['interviews', jobId] });
      queryClient.invalidateQueries({ queryKey: ['outbox', jobId] });
      setBanner({
        kind: 'success',
        text: `Generated & emailed ${created.length} private 1:1 booking link(s) to shortlisted candidates!`,
      });
    },
    onError: (err) => {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Failed to send booking links',
      });
    },
  });

  const resendInviteMutation = useMutation({
    mutationFn: (interviewId: string) => api.sendInterviewInvite(interviewId),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['outbox', jobId] });
      setBanner({
        kind: 'success',
        text: `Booking link emailed to ${res.to_email}.`,
      });
    },
    onError: (err) => {
      setBanner({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Failed to email booking link',
      });
    },
  });

  if (isLoading || !job) {
    return <div className="min-h-screen flex items-center justify-center text-slate-500">Loading workspace...</div>;
  }

  const publicApplyUrl = `${window.location.origin}/apply/${job.slug}`;
  const selectedCandidate: Candidate | undefined =
    candidates.find((c) => c.id === selectedCandidateId) ?? candidates[0];

  const actionableOutboxCount = outbox.filter(
    (d) => d.status === 'pending_approval' || d.status === 'failed'
  ).length;

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-white border-b border-slate-200 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-6 py-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <Link to="/" className="p-2 rounded-lg hover:bg-slate-100 text-slate-600">
              <ArrowLeft size={18} />
            </Link>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl font-bold text-slate-900">{job.title}</h1>
                <span
                  className={`text-xs font-semibold uppercase px-2.5 py-0.5 rounded-full ${
                    job.status === 'published'
                      ? 'bg-emerald-50 text-emerald-700'
                      : 'bg-amber-50 text-amber-700'
                  }`}
                >
                  {job.status}
                </span>
                {job.blind_review_enabled && (
                  <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-violet-50 text-violet-700">
                    Blind Review ON
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-500">
                {job.company_name} · JD v{job.jd_version} · {job.candidate_count} applicants
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {job.status === 'published' ? (
              <>
                <button
                  onClick={() => {
                    navigator.clipboard.writeText(publicApplyUrl);
                    setBanner({ kind: 'info', text: 'Copied Public Application Portal URL to clipboard.' });
                  }}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  <Copy size={14} /> Copy Apply Link
                </button>
                <a
                  href={publicApplyUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-indigo-200 bg-indigo-50 text-indigo-700 text-xs font-semibold"
                >
                  <ExternalLink size={14} /> Public Portal
                </a>
              </>
            ) : (
              <button
                onClick={() => publishMutation.mutate()}
                disabled={publishMutation.isPending || !job.jd_markdown}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold disabled:opacity-50"
              >
                <CheckCircle2 size={14} /> Publish Role
              </button>
            )}
            <button
              onClick={() => socialMutation.mutate()}
              disabled={socialMutation.isPending}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-blue-200 bg-blue-50 text-xs font-semibold text-blue-700 hover:bg-blue-100 disabled:opacity-50"
            >
              <Share2 size={14} />{' '}
              {socialMutation.isPending
                ? 'Posting...'
                : job.social_posted
                  ? 'Posted to Facebook'
                  : 'Post to Facebook'}
            </button>
          </div>
        </div>

        {/* Workspace Tabs */}
        <div className="max-w-7xl mx-auto px-6 flex gap-6 border-t border-slate-100 text-sm font-semibold">
          <TabButton active={tab === 'jd'} onClick={() => setTab('jd')} icon={<FileText size={15} />}>
            JD & Rubric
          </TabButton>
          <TabButton
            active={tab === 'candidates'}
            onClick={() => setTab('candidates')}
            icon={<Users size={15} />}
          >
            Candidates ({candidates.length})
          </TabButton>
          <TabButton active={tab === 'outbox'} onClick={() => setTab('outbox')} icon={<Mail size={15} />}>
            HITL Outbox {actionableOutboxCount > 0 && `(${actionableOutboxCount})`}
          </TabButton>
          <TabButton
            active={tab === 'interviews'}
            onClick={() => setTab('interviews')}
            icon={<Calendar size={15} />}
          >
            1:1 Interviews ({interviews.length})
          </TabButton>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-6 space-y-6">
        {banner && (
          <div
            className={`p-3.5 rounded-xl border text-sm flex items-center justify-between gap-3 ${
              banner.kind === 'error'
                ? 'bg-rose-50 border-rose-200 text-rose-800'
                : banner.kind === 'success'
                  ? 'bg-emerald-50 border-emerald-200 text-emerald-800'
                  : 'bg-indigo-50 border-indigo-200 text-indigo-800'
            }`}
          >
            <span>{banner.text}</span>
            <button onClick={() => setBanner(null)} className="text-xs font-bold underline shrink-0">
              Dismiss
            </button>
          </div>
        )}

        {/* TAB 1: JD & RUBRIC */}
        {tab === 'jd' && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="font-bold text-slate-900 flex items-center gap-2">
                  <Sparkles size={17} className="text-indigo-600" /> Job Description (v{job.jd_version})
                </h2>
                <button
                  onClick={() => generateMutation.mutate()}
                  disabled={generateMutation.isPending}
                  className="text-xs font-semibold px-3 py-1.5 rounded-lg border border-slate-200 hover:bg-slate-50"
                >
                  {generateMutation.isPending ? 'Generating...' : 'Regenerate JD'}
                </button>
              </div>

              <div className="prose prose-slate prose-sm max-w-none bg-slate-50 rounded-xl p-6 border border-slate-100">
                <ReactMarkdown>{job.jd_markdown || '_No JD generated yet._'}</ReactMarkdown>
              </div>

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  if (revisePrompt.trim()) reviseMutation.mutate();
                }}
                className="flex gap-2 pt-2"
              >
                <input
                  value={revisePrompt}
                  onChange={(e) => setRevisePrompt(e.target.value)}
                  placeholder="Targeted revision instructions (e.g., emphasize PyTorch & distributed systems, add salary band)..."
                  className="flex-1 px-3 py-2 border border-slate-200 rounded-lg text-sm"
                />
                <button
                  type="submit"
                  disabled={reviseMutation.isPending || !revisePrompt.trim()}
                  className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-semibold disabled:opacity-50"
                >
                  {reviseMutation.isPending ? 'Revising...' : 'Revise'}
                </button>
              </form>
            </div>

            <div className="space-y-6">
              <RubricEditorCard
                rubric={job.rubric}
                blindReview={job.blind_review_enabled}
                saving={rubricMutation.isPending}
                onSave={(rubric, blind) => rubricMutation.mutate({ rubric, blind })}
              />

              {revisions.length > 0 && (
                <div className="bg-white rounded-2xl border border-slate-200 p-5">
                  <h3 className="font-bold text-slate-900 mb-3">Version History</h3>
                  <div className="space-y-2 text-xs">
                    {revisions.map((r) => (
                      <div key={r.id} className="p-2.5 rounded-lg bg-slate-50 border border-slate-100">
                        <div className="flex justify-between font-semibold text-slate-700">
                          <span>Version {r.version}</span>
                          {r.quality_score !== null && <span>Quality: {r.quality_score}/100</span>}
                        </div>
                        {r.feedback && <p className="text-slate-500 mt-1">{r.feedback}</p>}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        )}

        {/* TAB 2: CANDIDATES & AI SCORECARDS */}
        {tab === 'candidates' && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-4 rounded-xl border border-slate-200">
              <div className="flex items-center gap-3">
                <label className="inline-flex items-center gap-2 px-4 py-2 rounded-lg border border-slate-200 text-sm font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer">
                  <Upload size={15} />
                  {uploadMutation.isPending ? 'Uploading...' : 'Upload Resumes (PDF/DOCX/TXT)'}
                  <input
                    type="file"
                    multiple
                    accept=".pdf,.docx,.txt"
                    className="hidden"
                    onChange={(e) => {
                      if (e.target.files?.length) uploadMutation.mutate(e.target.files);
                    }}
                  />
                </label>
                {isScreeningActive && (
                  <span className="inline-flex items-center gap-2 text-xs font-semibold text-indigo-700 bg-indigo-50 px-3 py-1.5 rounded-full">
                    <Loader2 size={14} className="animate-spin" /> AI Screening in progress...
                  </span>
                )}
              </div>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => evaluateMutation.mutate(false)}
                  disabled={evaluateMutation.isPending || isScreeningActive || unscreenedCount === 0}
                  className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold disabled:opacity-50"
                >
                  <Brain size={16} />
                  Screen New ({unscreenedCount})
                </button>
                <button
                  onClick={() => evaluateMutation.mutate(true)}
                  disabled={evaluateMutation.isPending || isScreeningActive || candidates.length === 0}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 text-slate-700 hover:bg-slate-50 text-xs font-semibold disabled:opacity-50"
                  title="Re-run AI evaluation on all candidates without overwriting recruiter overrides"
                >
                  <RefreshCw size={14} /> Re-screen All
                </button>
              </div>
            </div>

            {/* Semantic Talent Search + Compare Bar */}
            {candidates.length > 0 && (
              <div className="flex flex-wrap items-center justify-between gap-3 bg-white p-3.5 rounded-xl border border-slate-200">
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    setActiveSearch(searchQuery.trim());
                  }}
                  className="flex-1 min-w-[260px] flex items-center gap-2"
                >
                  <div className="relative flex-1">
                    <Search size={15} className="absolute left-3 top-2.5 text-slate-400" />
                    <input
                      value={searchQuery}
                      onChange={(e) => {
                        setSearchQuery(e.target.value);
                        if (!e.target.value.trim()) setActiveSearch('');
                      }}
                      placeholder="Semantic Talent Search (e.g. 'FastAPI pgvector production evals')..."
                      className="w-full pl-9 pr-3 py-2 text-xs border border-slate-200 rounded-lg focus:outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>
                  <button
                    type="submit"
                    disabled={searching || searchQuery.trim().length < 2}
                    className="px-3 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold disabled:opacity-50"
                  >
                    {searching ? 'Searching...' : 'Vector Search'}
                  </button>
                  {activeSearch && (
                    <button
                      type="button"
                      onClick={() => {
                        setSearchQuery('');
                        setActiveSearch('');
                      }}
                      className="text-xs text-slate-500 underline"
                    >
                      Clear
                    </button>
                  )}
                </form>

                {compareIds.length >= 2 && (
                  <button
                    type="button"
                    onClick={() => setShowCompare(true)}
                    className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-violet-600 hover:bg-violet-700 text-white text-xs font-semibold"
                  >
                    <Columns2 size={14} /> Compare Selected ({compareIds.length})
                  </button>
                )}
              </div>
            )}

            {candidates.length === 0 ? (
              <div className="bg-white rounded-2xl border border-dashed border-slate-300 p-12 text-center text-sm text-slate-500">
                No candidates yet. Upload resumes above or publish the role to accept applications at{' '}
                <span className="font-mono text-indigo-600">/apply/{job.slug}</span>.
              </div>
            ) : (
              <div className="grid grid-cols-1 lg:grid-cols-5 gap-6">
                {/* Ranked Candidate List */}
                <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 divide-y divide-slate-100 overflow-hidden">
                  {(activeSearch
                    ? searchHits.map((h) => ({ cand: h.candidate, querySim: h.query_similarity }))
                    : candidates.map((c) => ({ cand: c, querySim: null as number | null }))
                  ).map(({ cand, querySim }) => {
                    const isChecked = compareIds.includes(cand.id);
                    return (
                      <div
                        key={cand.id}
                        className={`p-4 transition flex items-start gap-3 ${
                          selectedCandidate?.id === cand.id ? 'bg-indigo-50/70' : 'hover:bg-slate-50'
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={isChecked}
                          onChange={() =>
                            setCompareIds((prev) =>
                              prev.includes(cand.id)
                                ? prev.filter((id) => id !== cand.id)
                                : prev.length < 3
                                  ? [...prev, cand.id]
                                  : prev
                            )
                          }
                          title="Select to compare (up to 3)"
                          className="mt-1"
                        />
                        <button
                          onClick={() => setSelectedCandidateId(cand.id)}
                          className="flex-1 text-left min-w-0"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-semibold text-sm text-slate-900 truncate">
                              {cand.full_name}
                            </span>
                            <span className="font-bold text-sm text-indigo-700 shrink-0">
                              {querySim !== null ? (
                                `${Math.round(querySim * 100)}% match`
                              ) : cand.stage === 'screening' ? (
                                <Loader2 size={15} className="animate-spin inline" />
                              ) : cand.overall_score !== null ? (
                                `${cand.overall_score}/100`
                              ) : (
                                'Pending'
                              )}
                            </span>
                          </div>
                          <div className="flex items-center justify-between mt-1.5 text-xs">
                            <span className="text-slate-500 truncate">{cand.email}</span>
                            <div className="flex items-center gap-1.5">
                              {cand.prompt_injection_flagged && (
                                <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-rose-100 text-rose-700 font-semibold">
                                  <ShieldAlert size={12} /> Injection
                                </span>
                              )}
                              <StageBadge stage={cand.stage} />
                            </div>
                          </div>
                        </button>
                      </div>
                    );
                  })}
                </div>

                {/* Candidate Scorecard Detail */}
                <div className="lg:col-span-3 bg-white rounded-2xl border border-slate-200 p-6">
                  {selectedCandidate ? (
                    <div className="space-y-5">
                      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
                        <div>
                          <div className="flex items-center gap-2">
                            <h3 className="text-xl font-bold text-slate-900">{selectedCandidate.full_name}</h3>
                            {selectedCandidate.recruiter_override_decision && (
                              <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-slate-100 text-slate-700">
                                Human Override
                              </span>
                            )}
                          </div>
                          <p className="text-xs text-slate-500 mt-0.5">
                            {selectedCandidate.email} · Source: {selectedCandidate.source}
                            {selectedCandidate.evaluation_json && (
                              <> · AI Rec: <strong className="capitalize">{selectedCandidate.evaluation_json.decision}</strong></>
                            )}
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          {(['shortlisted', 'maybe', 'rejected'] as const).map((dec) => (
                            <button
                              key={dec}
                              disabled={decisionMutation.isPending}
                              onClick={() =>
                                decisionMutation.mutate({ id: selectedCandidate.id, decision: dec })
                              }
                              className={`px-3 py-1.5 rounded-lg text-xs font-semibold capitalize border transition disabled:opacity-50 ${
                                selectedCandidate.stage === dec
                                  ? 'bg-slate-900 text-white border-slate-900'
                                  : 'border-slate-200 text-slate-600 hover:bg-slate-50'
                              }`}
                            >
                              {dec}
                            </button>
                          ))}
                        </div>
                      </div>

                      {selectedCandidate.evaluation_error && (
                        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs">
                          <strong>Evaluation Error:</strong> {selectedCandidate.evaluation_error}
                        </div>
                      )}

                      {selectedCandidate.prompt_injection_flagged && (
                        <div className="p-3.5 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-start gap-2">
                          <AlertTriangle size={16} className="shrink-0 mt-0.5" />
                          <div>
                            <strong>Prompt Injection Attempt Flagged</strong>
                            <p className="mt-0.5">
                              {selectedCandidate.evaluation_json?.injection_evidence.join('; ') ||
                                'Suspicious instruction override detected in resume text.'}
                            </p>
                          </div>
                        </div>
                      )}

                      {selectedCandidate.evaluation_json ? (
                        <div className="space-y-4">
                          <div className="grid grid-cols-3 gap-3 text-center">
                            <div className="p-3 rounded-xl bg-slate-50">
                              <div className="text-xs text-slate-500">Rubric Score</div>
                              <div className="text-2xl font-extrabold text-indigo-600">
                                {selectedCandidate.overall_score}
                              </div>
                            </div>
                            <div className="p-3 rounded-xl bg-slate-50">
                              <div className="text-xs text-slate-500">Semantic Match</div>
                              <div className="text-2xl font-extrabold text-slate-800">
                                {Math.round((selectedCandidate.semantic_similarity ?? 0) * 100)}%
                              </div>
                            </div>
                            <div className="p-3 rounded-xl bg-slate-50">
                              <div className="text-xs text-slate-500">Confidence</div>
                              <div className="text-2xl font-extrabold text-emerald-600">
                                {Math.round(selectedCandidate.evaluation_json.confidence * 100)}%
                              </div>
                            </div>
                          </div>

                          <p className="text-sm text-slate-700">{selectedCandidate.evaluation_json.summary}</p>

                          <div className="space-y-3">
                            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">
                              Rubric Breakdown & Evidence Citations
                            </h4>
                            {selectedCandidate.evaluation_json.criterion_scores.map((cs) => (
                              <div
                                key={cs.criterion_name}
                                className="p-3.5 rounded-xl border border-slate-100 bg-slate-50/70 space-y-1.5"
                              >
                                <div className="flex justify-between text-sm font-semibold">
                                  <span>
                                    {cs.criterion_name}{' '}
                                    <span className="text-xs text-slate-400">({cs.weight}%)</span>
                                  </span>
                                  <span className="text-indigo-700">{cs.score}/100</span>
                                </div>
                                <p className="text-xs text-slate-600">{cs.rationale}</p>
                                {cs.evidence_quotes.length > 0 && (
                                  <div className="space-y-1 pt-1">
                                    {cs.evidence_quotes.map((q, i) => (
                                      <blockquote
                                        key={i}
                                        className="text-xs italic text-slate-500 border-l-2 border-indigo-300 pl-2.5"
                                      >
                                        “{q}”
                                      </blockquote>
                                    ))}
                                  </div>
                                )}
                              </div>
                            ))}
                          </div>

                          {/* AI Interview Copilot Panel */}
                          <div className="pt-4 border-t border-slate-100 space-y-3">
                            <div className="flex items-center justify-between">
                              <h4 className="text-xs font-bold uppercase tracking-wider text-indigo-700 flex items-center gap-1.5">
                                <MessageSquareQuote size={14} /> AI Interview Copilot
                              </h4>
                              <button
                                type="button"
                                disabled={interviewGuideMutation.isPending}
                                onClick={() => interviewGuideMutation.mutate(selectedCandidate.id)}
                                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-50 hover:bg-indigo-100 text-indigo-700 text-xs font-semibold disabled:opacity-50"
                              >
                                <Sparkles size={13} />
                                {interviewGuideMutation.isPending
                                  ? 'Generating Guide...'
                                  : selectedCandidate.interview_guide_json
                                    ? 'Regenerate Guide'
                                    : 'Generate Tailored Interview Guide'}
                              </button>
                            </div>

                            {selectedCandidate.interview_guide_json && (
                              <div className="space-y-3">
                                <p className="text-xs text-slate-600 bg-indigo-50/60 p-3 rounded-xl border border-indigo-100">
                                  {selectedCandidate.interview_guide_json.candidate_focus_summary} (
                                  {selectedCandidate.interview_guide_json.recommended_duration_minutes} min)
                                </p>
                                {selectedCandidate.interview_guide_json.questions.map((q, idx) => (
                                  <div
                                    key={idx}
                                    className="p-3.5 rounded-xl border border-slate-200 bg-white space-y-1.5 text-xs"
                                  >
                                    <div className="flex items-center justify-between gap-2">
                                      <span className="font-bold uppercase text-[10px] px-2 py-0.5 rounded-full bg-slate-100 text-slate-700">
                                        {q.category.replace('_', ' ')}
                                      </span>
                                      <span className="text-slate-400 truncate">{q.target_signal}</span>
                                    </div>
                                    <p className="font-semibold text-slate-900 text-sm">{q.question}</p>
                                    <p className="text-emerald-700">
                                      <strong>Strong signal:</strong> {q.strong_answer_rubric}
                                    </p>
                                    <p className="text-rose-700">
                                      <strong>Red flag:</strong> {q.red_flag_signal}
                                    </p>
                                  </div>
                                ))}
                              </div>
                            )}
                          </div>
                        </div>
                      ) : (
                        <p className="text-sm text-slate-500">
                          Not yet evaluated. Click <strong>Screen New</strong> above.
                        </p>
                      )}
                    </div>
                  ) : null}
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 3: HITL OUTBOX */}
        {tab === 'outbox' && (
          <div className="space-y-4">
            <div className="bg-white rounded-xl border border-slate-200 p-4 text-sm text-slate-600">
              <strong>Human-in-the-Loop Safety Gate:</strong> AI drafts personalized candidate communications,
              but nothing is ever sent until a recruiter explicitly reviews and approves it below.
            </div>
            {outbox.length === 0 ? (
              <div className="bg-white rounded-2xl border border-dashed border-slate-300 p-10 text-center text-sm text-slate-500">
                No email drafts yet. Shortlist or reject a candidate (or run AI Screening) to populate drafts.
              </div>
            ) : (
              <div className="space-y-4">
                {outbox.map((draft) => (
                  <OutboxCard
                    key={draft.id}
                    draft={draft}
                    onApprove={() => approveSendMutation.mutate(draft.id)}
                    onSave={(subject, body) =>
                      updateDraftMutation.mutate({ id: draft.id, subject, body })
                    }
                    approving={approveSendMutation.isPending}
                    saving={updateDraftMutation.isPending}
                  />
                ))}
              </div>
            )}
          </div>
        )}

        {/* TAB 4: 1:1 INTERVIEWS */}
        {tab === 'interviews' && (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-4">
              <h3 className="font-bold text-slate-900">Add Available 1:1 Slot</h3>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  createSlotMutation.mutate();
                }}
                className="space-y-3"
              >
                <input
                  required
                  value={interviewerName}
                  onChange={(e) => setInterviewerName(e.target.value)}
                  placeholder="Interviewer Name"
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm"
                />
                <input
                  type="email"
                  required
                  value={interviewerEmail}
                  onChange={(e) => setInterviewerEmail(e.target.value)}
                  placeholder="Interviewer Email"
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm"
                />
                <div>
                  <label className="text-xs text-slate-500">Start Time</label>
                  <input
                    type="datetime-local"
                    required
                    value={slotStart}
                    onChange={(e) => setSlotStart(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm"
                  />
                </div>
                <div>
                  <label className="text-xs text-slate-500">End Time</label>
                  <input
                    type="datetime-local"
                    required
                    value={slotEnd}
                    onChange={(e) => setSlotEnd(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm"
                  />
                </div>
                <button
                  type="submit"
                  disabled={createSlotMutation.isPending}
                  className="w-full py-2 rounded-lg bg-slate-900 text-white text-sm font-semibold"
                >
                  Add Slot
                </button>
              </form>

              <div className="pt-3 border-t border-slate-100 space-y-2">
                <h4 className="text-xs font-bold uppercase text-slate-500">Slots ({slots.length})</h4>
                {slots.map((s) => (
                  <div key={s.id} className="text-xs p-2.5 rounded-lg bg-slate-50 flex justify-between">
                    <span>{new Date(s.start_time).toLocaleString()}</span>
                    <span className={s.is_booked ? 'text-emerald-600 font-bold' : 'text-slate-400'}>
                      {s.is_booked ? 'Booked' : 'Open'}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            <div className="lg:col-span-2 bg-white rounded-2xl border border-slate-200 p-6 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="font-bold text-slate-900">Private 1:1 Candidate Interviews</h3>
                  <p className="text-xs text-slate-500">
                    Each shortlisted candidate receives an isolated booking link & unique `.ics` invite.
                  </p>
                </div>
                <button
                  onClick={() => inviteMutation.mutate()}
                  disabled={inviteMutation.isPending}
                  className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold"
                >
                  {inviteMutation.isPending ? 'Generating...' : 'Invite Shortlisted Candidates'}
                </button>
              </div>

              {interviews.length === 0 ? (
                <p className="text-sm text-slate-500 py-8 text-center">
                  No interview invitations created yet.
                </p>
              ) : (
                <div className="space-y-3">
                  {interviews.map((iv) => (
                    <div
                      key={iv.id}
                      className="p-4 rounded-xl border border-slate-200 flex flex-wrap items-center justify-between gap-3"
                    >
                      <div>
                        <div className="font-semibold text-sm text-slate-900">
                          {iv.candidate_name} <span className="text-xs text-slate-400">({iv.candidate_email})</span>
                        </div>
                        <div className="text-xs text-slate-500 mt-0.5">
                          Status: <strong className="capitalize">{iv.status.replace('_', ' ')}</strong>
                          {iv.start_time && ` · ${new Date(iv.start_time).toLocaleString()}`}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        {iv.status === 'pending_booking' && (
                          <button
                            onClick={() => resendInviteMutation.mutate(iv.id)}
                            disabled={resendInviteMutation.isPending}
                            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold disabled:opacity-50"
                          >
                            <Send size={13} /> Email Booking Link
                          </button>
                        )}
                        {iv.booking_url && (
                          <a
                            href={iv.booking_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-indigo-200 text-indigo-700 text-xs font-semibold"
                          >
                            <ExternalLink size={13} /> Booking Link
                          </a>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </main>

      {showCompare && (
        <CompareCandidatesModal
          candidates={candidates.filter((c) => compareIds.includes(c.id))}
          onClose={() => setShowCompare(false)}
        />
      )}
    </div>
  );
}

function TabButton({
  active,
  onClick,
  icon,
  children,
}: {
  active: boolean;
  onClick: () => void;
  icon: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <button
      onClick={onClick}
      className={`inline-flex items-center gap-2 py-3 border-b-2 transition ${
        active
          ? 'border-indigo-600 text-indigo-600'
          : 'border-transparent text-slate-500 hover:text-slate-800'
      }`}
    >
      {icon}
      {children}
    </button>
  );
}

function StageBadge({ stage }: { stage: string }) {
  const styles: Record<string, string> = {
    shortlisted: 'bg-emerald-50 text-emerald-700',
    interview_scheduled: 'bg-indigo-50 text-indigo-700',
    maybe: 'bg-amber-50 text-amber-700',
    rejected: 'bg-rose-50 text-rose-700',
    screening: 'bg-sky-50 text-sky-700',
    applied: 'bg-slate-100 text-slate-600',
  };
  return (
    <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold capitalize ${styles[stage] ?? styles.applied}`}>
      {stage.replace('_', ' ')}
    </span>
  );
}

function OutboxCard({
  draft,
  onApprove,
  onSave,
  approving,
  saving,
}: {
  draft: OutreachDraft;
  onApprove: () => void;
  onSave: (subject: string, body: string) => void;
  approving: boolean;
  saving: boolean;
}) {
  const [editing, setEditing] = useState(false);
  const [subject, setSubject] = useState(draft.subject);
  const [body, setBody] = useState(draft.body_markdown);

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-indigo-600 mr-2">
            {draft.email_type.replace('_', ' ')}
          </span>
          <span className="text-sm font-semibold text-slate-900">{draft.subject}</span>
          <p className="text-xs text-slate-500">To: {draft.to_email}</p>
        </div>
        <div className="flex items-center gap-2">
          {draft.status === 'sent' ? (
            <span className="inline-flex items-center gap-1 px-3 py-1 rounded-full bg-emerald-50 text-emerald-700 text-xs font-semibold">
              <CheckCircle2 size={14} /> Sent
            </span>
          ) : (
            <>
              <button
                type="button"
                onClick={() => setEditing((v) => !v)}
                className="inline-flex items-center gap-1 px-3 py-2 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50 text-xs font-semibold"
              >
                <Edit3 size={13} /> {editing ? 'Cancel' : 'Edit'}
              </button>
              <button
                onClick={onApprove}
                disabled={approving}
                className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-white text-xs font-semibold disabled:opacity-50 ${
                  draft.status === 'failed'
                    ? 'bg-rose-600 hover:bg-rose-700'
                    : 'bg-indigo-600 hover:bg-indigo-700'
                }`}
              >
                <Send size={13} /> {draft.status === 'failed' ? 'Retry Send' : 'Approve & Send'}
              </button>
            </>
          )}
        </div>
      </div>

      {draft.status === 'failed' && draft.error_message && (
        <div className="p-3 rounded-xl bg-rose-50 border border-rose-200 text-rose-800 text-xs flex items-start gap-2">
          <AlertTriangle size={15} className="shrink-0 mt-0.5" />
          <div>
            <strong>Delivery Failed:</strong> {draft.error_message}
          </div>
        </div>
      )}

      {editing ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            onSave(subject, body);
            setEditing(false);
          }}
          className="space-y-3"
        >
          <input
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm font-medium"
          />
          <textarea
            rows={6}
            value={body}
            onChange={(e) => setBody(e.target.value)}
            className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm font-mono"
          />
          <button
            type="submit"
            disabled={saving}
            className="px-4 py-2 rounded-lg bg-slate-900 text-white text-xs font-semibold"
          >
            {saving ? 'Saving...' : 'Save Draft'}
          </button>
        </form>
      ) : (
        <div className="prose prose-sm prose-slate max-w-none bg-slate-50 p-4 rounded-xl border border-slate-100">
          <ReactMarkdown>{draft.body_markdown}</ReactMarkdown>
        </div>
      )}
    </div>
  );
}
