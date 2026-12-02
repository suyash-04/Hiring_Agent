import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  Briefcase,
  CalendarCheck,
  Cpu,
  ExternalLink,
  LogOut,
  Plus,
  Sparkles,
  Trash2,
  Users,
} from 'lucide-react';
import { api, setAuthToken } from '../lib/api';

export default function DashboardPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [showCreate, setShowCreate] = useState(false);
  const [title, setTitle] = useState('');
  const [companyName, setCompanyName] = useState('');
  const [rawRequirements, setRawRequirements] = useState('');
  const [blindReview, setBlindReview] = useState(true);

  const { data: jobs = [], isLoading: jobsLoading } = useQuery({
    queryKey: ['jobs'],
    queryFn: api.listJobs,
  });

  const { data: telemetry } = useQuery({
    queryKey: ['telemetry'],
    queryFn: api.getTelemetry,
  });

  const { data: auditLogs = [] } = useQuery({
    queryKey: ['audit-logs'],
    queryFn: () => api.listAuditLogs(15),
  });

  const createMutation = useMutation({
    mutationFn: async () => {
      const job = await api.createJob({
        title,
        company_name: companyName,
        raw_requirements: rawRequirements,
        blind_review_enabled: blindReview,
      });
      await api.generateJD(job.id);
      return job;
    },
    onSuccess: (job) => {
      queryClient.invalidateQueries({ queryKey: ['jobs'] });
      queryClient.invalidateQueries({ queryKey: ['telemetry'] });
      setShowCreate(false);
      navigate(`/jobs/${job.id}`);
    },
  });

  const deleteMutation = useMutation({
    mutationFn: api.deleteJob,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['jobs'] });
      queryClient.invalidateQueries({ queryKey: ['telemetry'] });
    },
  });

  const logout = () => {
    setAuthToken(null);
    navigate('/login', { replace: true });
  };

  return (
    <div className="min-h-screen bg-slate-50">
      <header className="bg-white border-b border-slate-200 sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-indigo-600 text-white flex items-center justify-center">
              <Sparkles size={18} />
            </div>
            <div>
              <span className="font-bold text-slate-900">Hiring AI</span>
              <span className="ml-2 text-xs font-medium px-2 py-0.5 rounded-full bg-indigo-50 text-indigo-700">
                v2.0 Production
              </span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={() => setShowCreate(true)}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-sm font-semibold transition"
            >
              <Plus size={16} /> New Hiring Campaign
            </button>
            <button
              onClick={logout}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-100 text-sm"
            >
              <LogOut size={15} /> Sign Out
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-6 py-8 space-y-8">
        {/* KPI & Telemetry Strip */}
        <section className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            icon={<Briefcase size={18} className="text-indigo-600" />}
            label="Active Campaigns"
            value={String(telemetry?.total_jobs ?? jobs.length)}
          />
          <StatCard
            icon={<Users size={18} className="text-emerald-600" />}
            label="Candidates / Shortlisted"
            value={`${telemetry?.total_candidates ?? 0} / ${telemetry?.shortlisted_candidates ?? 0}`}
          />
          <StatCard
            icon={<CalendarCheck size={18} className="text-amber-600" />}
            label="1:1 Interviews Booked"
            value={String(telemetry?.scheduled_interviews ?? 0)}
          />
          <StatCard
            icon={<Cpu size={18} className="text-violet-600" />}
            label="LLM Calls & Cost"
            value={`${telemetry?.total_llm_calls ?? 0} ($${(telemetry?.total_cost_usd ?? 0).toFixed(4)})`}
            sub={`Avg latency: ${telemetry?.avg_latency_ms ?? 0}ms`}
          />
        </section>

        {/* Campaigns Grid */}
        <section>
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-bold text-slate-900">Hiring Campaigns</h2>
          </div>

          {jobsLoading ? (
            <div className="p-12 text-center text-slate-500 bg-white rounded-xl border border-slate-200">
              Loading campaigns...
            </div>
          ) : jobs.length === 0 ? (
            <div className="p-12 text-center bg-white rounded-xl border border-dashed border-slate-300">
              <Briefcase className="mx-auto text-slate-300 mb-3" size={36} />
              <h3 className="font-semibold text-slate-800 mb-1">No hiring campaigns yet</h3>
              <p className="text-sm text-slate-500 mb-4">
                Create your first role to generate a bias-audited JD, weighted rubric, and public application portal.
              </p>
              <button
                onClick={() => setShowCreate(true)}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-semibold"
              >
                <Plus size={16} /> Create Campaign
              </button>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
              {jobs.map((job) => (
                <div
                  key={job.id}
                  className="bg-white rounded-xl border border-slate-200 p-5 flex flex-col justify-between hover:border-indigo-300 hover:shadow-md transition"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2 mb-2">
                      <span
                        className={`text-xs font-semibold uppercase tracking-wider px-2.5 py-0.5 rounded-full ${
                          job.status === 'published'
                            ? 'bg-emerald-50 text-emerald-700'
                            : 'bg-amber-50 text-amber-700'
                        }`}
                      >
                        {job.status}
                      </span>
                      <button
                        onClick={() => deleteMutation.mutate(job.id)}
                        className="text-slate-400 hover:text-rose-600 p-1"
                        title="Delete campaign"
                      >
                        <Trash2 size={15} />
                      </button>
                    </div>
                    <h3 className="font-bold text-slate-900 text-lg">{job.title}</h3>
                    <p className="text-sm text-slate-500 mb-4">{job.company_name}</p>

                    <div className="flex items-center gap-4 text-xs text-slate-600 mb-4">
                      <span>
                        <strong className="text-slate-900">{job.candidate_count}</strong> applicants
                      </span>
                      <span>
                        <strong className="text-emerald-700">{job.shortlisted_count}</strong> shortlisted
                      </span>
                      <span>JD v{job.jd_version}</span>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 pt-3 border-t border-slate-100">
                    <Link
                      to={`/jobs/${job.id}`}
                      className="flex-1 text-center py-2 rounded-lg bg-slate-900 hover:bg-indigo-600 text-white text-xs font-semibold transition"
                    >
                      Open Workbench
                    </Link>
                    {job.status === 'published' && (
                      <Link
                        to={`/apply/${job.slug}`}
                        target="_blank"
                        className="p-2 rounded-lg border border-slate-200 text-slate-600 hover:text-indigo-600 hover:border-indigo-300"
                        title="Open Public Apply Portal"
                      >
                        <ExternalLink size={15} />
                      </Link>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Workflow Telemetry Table */}
        {telemetry && telemetry.by_workflow.length > 0 && (
          <section className="bg-white rounded-xl border border-slate-200 p-5">
            <div className="flex items-center gap-2 mb-4">
              <Activity size={18} className="text-indigo-600" />
              <h2 className="font-bold text-slate-900">AI Observability & Token Ledger</h2>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm text-left">
                <thead className="text-xs uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="py-2 pr-4">Workflow</th>
                    <th className="py-2 pr-4">Calls</th>
                    <th className="py-2 pr-4">Total Tokens</th>
                    <th className="py-2 pr-4">Est. Cost (USD)</th>
                    <th className="py-2">Avg Latency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {telemetry.by_workflow.map((wf) => (
                    <tr key={wf.workflow_name}>
                      <td className="py-2.5 pr-4 font-mono text-xs text-slate-800">{wf.workflow_name}</td>
                      <td className="py-2.5 pr-4">{wf.calls}</td>
                      <td className="py-2.5 pr-4">{wf.tokens.toLocaleString()}</td>
                      <td className="py-2.5 pr-4">${wf.cost_usd.toFixed(5)}</td>
                      <td className="py-2.5">{wf.avg_latency_ms} ms</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {/* Recruiter Audit Trail */}
        {auditLogs.length > 0 && (
          <section className="bg-white rounded-xl border border-slate-200 p-5">
            <h2 className="font-bold text-slate-900 mb-3">Recruiter Compliance & Audit Trail</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-xs text-left">
                <thead className="uppercase text-slate-500 border-b border-slate-200">
                  <tr>
                    <th className="py-2 pr-4">Timestamp</th>
                    <th className="py-2 pr-4">Actor</th>
                    <th className="py-2 pr-4">Action</th>
                    <th className="py-2">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {auditLogs.map((log) => (
                    <tr key={log.id}>
                      <td className="py-2 pr-4 text-slate-500">
                        {new Date(log.created_at).toLocaleString()}
                      </td>
                      <td className="py-2 pr-4 font-medium text-slate-800">{log.actor_email}</td>
                      <td className="py-2 pr-4 font-mono text-indigo-700">{log.action}</td>
                      <td className="py-2 text-slate-600 font-mono">
                        {log.details ? JSON.stringify(log.details) : '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </main>

      {/* Create Campaign Modal */}
      {showCreate && (
        <div className="fixed inset-0 bg-slate-950/50 flex items-center justify-center p-4 z-50">
          <div className="bg-white rounded-2xl max-w-lg w-full p-6 shadow-2xl">
            <h3 className="text-lg font-bold text-slate-900 mb-4">New Hiring Campaign</h3>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                createMutation.mutate();
              }}
              className="space-y-4"
            >
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Role Title</label>
                <input
                  required
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Senior AI / Forward-Deployed Engineer"
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">Company Name</label>
                <input
                  required
                  value={companyName}
                  onChange={(e) => setCompanyName(e.target.value)}
                  placeholder="Acme AI Labs"
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-600 mb-1">
                  Role Requirements (Skills, Experience, Scope)
                </label>
                <textarea
                  required
                  rows={4}
                  value={rawRequirements}
                  onChange={(e) => setRawRequirements(e.target.value)}
                  placeholder="3+ years Python, FastAPI, PostgreSQL/pgvector, LangGraph, Docker, LLM evaluations, strong production ownership."
                  className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm"
                />
              </div>
              <label className="flex items-center gap-2 text-sm text-slate-700">
                <input
                  type="checkbox"
                  checked={blindReview}
                  onChange={(e) => setBlindReview(e.target.checked)}
                />
                Enable Blind Review Mode (redact candidate PII before LLM screening)
              </label>

              {createMutation.error && (
                <p className="text-xs text-rose-600">
                  {createMutation.error instanceof Error ? createMutation.error.message : 'Failed to create campaign'}
                </p>
              )}

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="px-4 py-2 rounded-lg border border-slate-200 text-sm text-slate-600"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={createMutation.isPending}
                  className="px-4 py-2 rounded-lg bg-indigo-600 text-white text-sm font-semibold disabled:opacity-50"
                >
                  {createMutation.isPending ? 'Architecting JD & Rubric...' : 'Create & Generate JD'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}

function StatCard({
  icon,
  label,
  value,
  sub,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  sub?: string;
}) {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4">
      <div className="flex items-center gap-2 text-xs font-semibold text-slate-500 mb-2">
        {icon}
        <span>{label}</span>
      </div>
      <div className="text-2xl font-bold text-slate-900">{value}</div>
      {sub && <div className="text-xs text-slate-400 mt-1">{sub}</div>}
    </div>
  );
}
