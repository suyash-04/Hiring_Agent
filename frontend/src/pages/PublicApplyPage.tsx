import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import ReactMarkdown from 'react-markdown';
import { CheckCircle2, FileUp, Sparkles } from 'lucide-react';
import { api } from '../lib/api';

export default function PublicApplyPage() {
  const { slug = '' } = useParams();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [phone, setPhone] = useState('');
  const [file, setFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submittedId, setSubmittedId] = useState<string | null>(null);

  const { data: job, isLoading, error: loadError } = useQuery({
    queryKey: ['public-job', slug],
    queryFn: () => api.getPublicJob(slug),
    enabled: Boolean(slug),
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file) {
      setError('Please attach your resume (PDF, DOCX, or TXT).');
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const formData = new FormData();
      formData.append('full_name', fullName);
      formData.append('email', email);
      if (phone) formData.append('phone', phone);
      formData.append('resume', file);
      const res = await api.applyToPublicJob(slug, formData);
      setSubmittedId(res.application_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Application failed');
    } finally {
      setSubmitting(false);
    }
  };

  if (isLoading) {
    return <div className="min-h-screen flex items-center justify-center text-slate-500">Loading role...</div>;
  }

  if (loadError || !job) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <div className="bg-white rounded-xl border border-slate-200 p-8 max-w-md text-center">
          <h1 className="text-xl font-bold text-slate-900 mb-2">Role Not Available</h1>
          <p className="text-sm text-slate-500">This position is closed or does not exist.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 py-10 px-4">
      <div className="max-w-4xl mx-auto grid grid-cols-1 lg:grid-cols-5 gap-8">
        <div className="lg:col-span-3 bg-white rounded-2xl border border-slate-200 p-8">
          <div className="flex items-center gap-2 text-indigo-600 text-xs font-bold uppercase tracking-wider mb-2">
            <Sparkles size={14} /> {job.company_name}
          </div>
          <h1 className="text-3xl font-extrabold text-slate-900 mb-6">{job.title}</h1>
          <div className="prose prose-slate prose-sm max-w-none">
            <ReactMarkdown>{job.jd_markdown}</ReactMarkdown>
          </div>
        </div>

        <div className="lg:col-span-2">
          <div className="bg-white rounded-2xl border border-slate-200 p-6 sticky top-8">
            {submittedId ? (
              <div className="text-center py-6">
                <CheckCircle2 className="mx-auto text-emerald-500 mb-3" size={44} />
                <h2 className="text-xl font-bold text-slate-900 mb-2">Application Received</h2>
                <p className="text-sm text-slate-600 mb-4">
                  Thank you for applying to <strong>{job.title}</strong> at <strong>{job.company_name}</strong>.
                </p>
                <p className="text-xs font-mono text-slate-400">Ref: {submittedId}</p>
              </div>
            ) : (
              <>
                <h2 className="text-lg font-bold text-slate-900 mb-1">Apply for this Role</h2>
                <p className="text-xs text-slate-500 mb-5">Upload your PDF, DOCX, or TXT resume directly.</p>

                {error && (
                  <div className="mb-4 p-3 rounded-lg bg-rose-50 text-rose-700 text-xs border border-rose-200">
                    {error}
                  </div>
                )}

                <form onSubmit={handleSubmit} className="space-y-4">
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Full Name</label>
                    <input
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Email Address</label>
                    <input
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Phone (Optional)</label>
                    <input
                      value={phone}
                      onChange={(e) => setPhone(e.target.value)}
                      className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-semibold text-slate-600 mb-1">Resume (PDF / DOCX / TXT)</label>
                    <label className="flex flex-col items-center justify-center border-2 border-dashed border-slate-200 rounded-xl p-5 cursor-pointer hover:border-indigo-400 transition">
                      <FileUp className="text-indigo-500 mb-2" size={22} />
                      <span className="text-xs text-slate-600 font-medium">
                        {file ? file.name : 'Click to select resume file'}
                      </span>
                      <input
                        type="file"
                        accept=".pdf,.docx,.txt"
                        className="hidden"
                        onChange={(e) => setFile(e.target.files?.[0] || null)}
                      />
                    </label>
                  </div>
                  <button
                    type="submit"
                    disabled={submitting}
                    className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-sm disabled:opacity-50"
                  >
                    {submitting ? 'Submitting...' : 'Submit Application'}
                  </button>
                </form>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
