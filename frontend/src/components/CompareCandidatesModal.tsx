import { X } from 'lucide-react';
import type { Candidate } from '../types/api';

interface Props {
  candidates: Candidate[];
  onClose: () => void;
}

export default function CompareCandidatesModal({ candidates, onClose }: Props) {
  const allCriteria = Array.from(
    new Set(
      candidates.flatMap((c) =>
        (c.evaluation_json?.criterion_scores ?? []).map((cs) => cs.criterion_name)
      )
    )
  );

  return (
    <div className="fixed inset-0 bg-slate-950/60 flex items-center justify-center p-4 z-50">
      <div className="bg-white rounded-2xl max-w-5xl w-full max-h-[85vh] overflow-hidden flex flex-col shadow-2xl">
        <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
          <div>
            <h3 className="font-bold text-slate-900">Side-by-Side Candidate Comparison</h3>
            <p className="text-xs text-slate-500">
              Comparing {candidates.length} candidates across rubric criteria, semantic match, and strengths/gaps
            </p>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-slate-100 text-slate-500">
            <X size={18} />
          </button>
        </div>

        <div className="overflow-auto p-6">
          <table className="w-full text-sm text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-200">
                <th className="py-2 pr-4 text-xs uppercase text-slate-500 w-44">Dimension</th>
                {candidates.map((c) => (
                  <th key={c.id} className="py-2 px-3 align-top">
                    <div className="font-bold text-slate-900">{c.full_name}</div>
                    <div className="text-xs text-slate-500 font-normal">{c.email}</div>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              <tr>
                <td className="py-3 pr-4 font-semibold text-xs text-slate-600">Overall Rubric Score</td>
                {candidates.map((c) => (
                  <td key={c.id} className="py-3 px-3 font-extrabold text-indigo-700 text-lg">
                    {c.overall_score !== null ? `${c.overall_score}/100` : 'Pending'}
                  </td>
                ))}
              </tr>
              <tr>
                <td className="py-3 pr-4 font-semibold text-xs text-slate-600">Semantic Similarity</td>
                {candidates.map((c) => (
                  <td key={c.id} className="py-3 px-3 font-semibold text-slate-700">
                    {c.semantic_similarity !== null ? `${Math.round(c.semantic_similarity * 100)}%` : '—'}
                  </td>
                ))}
              </tr>
              <tr>
                <td className="py-3 pr-4 font-semibold text-xs text-slate-600">Current Stage</td>
                {candidates.map((c) => (
                  <td key={c.id} className="py-3 px-3 capitalize font-medium text-slate-800">
                    {c.stage.replace('_', ' ')}
                  </td>
                ))}
              </tr>
              {allCriteria.map((critName) => (
                <tr key={critName}>
                  <td className="py-3 pr-4 font-semibold text-xs text-slate-600">{critName}</td>
                  {candidates.map((c) => {
                    const cs = c.evaluation_json?.criterion_scores.find(
                      (x) => x.criterion_name === critName
                    );
                    return (
                      <td key={c.id} className="py-3 px-3 align-top">
                        {cs ? (
                          <div>
                            <span className="font-bold text-slate-900">{cs.score}/100</span>
                            <p className="text-xs text-slate-500 mt-0.5">{cs.rationale}</p>
                          </div>
                        ) : (
                          <span className="text-slate-400">—</span>
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))}
              <tr>
                <td className="py-3 pr-4 font-semibold text-xs text-slate-600">Top Strengths</td>
                {candidates.map((c) => (
                  <td key={c.id} className="py-3 px-3 align-top text-xs text-emerald-800">
                    <ul className="list-disc pl-4 space-y-1">
                      {(c.evaluation_json?.strengths ?? []).slice(0, 3).map((s, i) => (
                        <li key={i}>{s}</li>
                      ))}
                    </ul>
                  </td>
                ))}
              </tr>
              <tr>
                <td className="py-3 pr-4 font-semibold text-xs text-slate-600">Key Gaps</td>
                {candidates.map((c) => (
                  <td key={c.id} className="py-3 px-3 align-top text-xs text-amber-800">
                    <ul className="list-disc pl-4 space-y-1">
                      {(c.evaluation_json?.gaps ?? []).slice(0, 3).map((g, i) => (
                        <li key={i}>{g}</li>
                      ))}
                    </ul>
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
