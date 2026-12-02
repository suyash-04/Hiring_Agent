import { useState } from 'react';
import { Edit3, Save, Sliders } from 'lucide-react';
import type { HiringRubric, RubricCriterion } from '../types/api';

interface Props {
  rubric: HiringRubric | null;
  blindReview: boolean;
  saving: boolean;
  onSave: (rubric: HiringRubric, blindReview: boolean) => void;
}

export default function RubricEditorCard({ rubric, blindReview, saving, onSave }: Props) {
  const [editing, setEditing] = useState(false);
  const [criteria, setCriteria] = useState<RubricCriterion[]>(rubric?.criteria ?? []);
  const [shortlistTh, setShortlistTh] = useState(rubric?.shortlist_threshold ?? 75);
  const [maybeTh, setMaybeTh] = useState(rubric?.maybe_threshold ?? 55);
  const [blind, setBlind] = useState(blindReview);

  const startEdit = () => {
    setCriteria(rubric?.criteria ? rubric.criteria.map((c) => ({ ...c })) : []);
    setShortlistTh(rubric?.shortlist_threshold ?? 75);
    setMaybeTh(rubric?.maybe_threshold ?? 55);
    setBlind(blindReview);
    setEditing(true);
  };

  const totalWeight = criteria.reduce((sum, c) => sum + (Number(c.weight) || 0), 0);

  if (!rubric) {
    return (
      <div className="bg-white rounded-2xl border border-slate-200 p-5">
        <h3 className="font-bold text-slate-900 mb-2">Weighted Hiring Rubric</h3>
        <p className="text-xs text-slate-500">Generate a JD to synthesize a weighted rubric.</p>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-2xl border border-slate-200 p-5 space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="font-bold text-slate-900 flex items-center gap-2">
          <Sliders size={15} className="text-indigo-600" /> Weighted Hiring Rubric
        </h3>
        {!editing ? (
          <button
            type="button"
            onClick={startEdit}
            className="inline-flex items-center gap-1 text-xs font-semibold px-2.5 py-1 rounded-lg border border-slate-200 text-slate-600 hover:bg-slate-50"
          >
            <Edit3 size={12} /> Customize
          </button>
        ) : (
          <button
            type="button"
            onClick={() => setEditing(false)}
            className="text-xs font-semibold text-slate-500 hover:text-slate-800"
          >
            Cancel
          </button>
        )}
      </div>

      {editing ? (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (totalWeight !== 100) return;
            onSave(
              {
                criteria,
                shortlist_threshold: shortlistTh,
                maybe_threshold: maybeTh,
              },
              blind
            );
            setEditing(false);
          }}
          className="space-y-3"
        >
          {criteria.map((c, idx) => (
            <div key={idx} className="p-3 rounded-xl bg-slate-50 border border-slate-200 space-y-2">
              <div className="flex items-center gap-2">
                <input
                  value={c.name}
                  onChange={(e) => {
                    const next = [...criteria];
                    next[idx] = { ...c, name: e.target.value };
                    setCriteria(next);
                  }}
                  className="flex-1 px-2 py-1 text-xs font-semibold border border-slate-200 rounded bg-white"
                />
                <input
                  type="number"
                  min={5}
                  max={100}
                  value={c.weight}
                  onChange={(e) => {
                    const next = [...criteria];
                    next[idx] = { ...c, weight: Number(e.target.value) };
                    setCriteria(next);
                  }}
                  className="w-16 px-2 py-1 text-xs font-bold text-indigo-700 border border-slate-200 rounded bg-white text-right"
                />
                <span className="text-xs text-slate-500">%</span>
              </div>
              <textarea
                rows={2}
                value={c.scoring_guide}
                onChange={(e) => {
                  const next = [...criteria];
                  next[idx] = { ...c, scoring_guide: e.target.value };
                  setCriteria(next);
                }}
                className="w-full px-2 py-1 text-xs border border-slate-200 rounded bg-white"
              />
            </div>
          ))}

          <div className="flex items-center justify-between text-xs font-semibold">
            <span className={totalWeight === 100 ? 'text-emerald-700' : 'text-rose-600'}>
              Total Weight: {totalWeight}% {totalWeight !== 100 && '(must equal 100%)'}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-2 text-xs">
            <label className="flex flex-col gap-1">
              <span className="text-slate-500">Shortlist ≥</span>
              <input
                type="number"
                min={50}
                max={95}
                value={shortlistTh}
                onChange={(e) => setShortlistTh(Number(e.target.value))}
                className="px-2 py-1 border border-slate-200 rounded"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="text-slate-500">Maybe ≥</span>
              <input
                type="number"
                min={30}
                max={85}
                value={maybeTh}
                onChange={(e) => setMaybeTh(Number(e.target.value))}
                className="px-2 py-1 border border-slate-200 rounded"
              />
            </label>
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-700">
            <input type="checkbox" checked={blind} onChange={(e) => setBlind(e.target.checked)} />
            Blind Review Mode (redact PII before LLM screening)
          </label>

          <button
            type="submit"
            disabled={saving || totalWeight !== 100}
            className="w-full inline-flex items-center justify-center gap-1.5 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-semibold disabled:opacity-50"
          >
            <Save size={13} /> {saving ? 'Saving...' : 'Save Rubric'}
          </button>
        </form>
      ) : (
        <div className="space-y-3">
          {rubric.criteria.map((c) => (
            <div key={c.name} className="p-3 rounded-xl bg-slate-50 border border-slate-100">
              <div className="flex items-center justify-between text-sm font-semibold text-slate-800">
                <span>{c.name}</span>
                <span className="text-indigo-600">{c.weight}%</span>
              </div>
              <p className="text-xs text-slate-500 mt-1">{c.scoring_guide}</p>
            </div>
          ))}
          <div className="flex justify-between text-xs text-slate-500 pt-2 border-t border-slate-100">
            <span>Shortlist ≥ {rubric.shortlist_threshold}</span>
            <span>Maybe ≥ {rubric.maybe_threshold}</span>
          </div>
        </div>
      )}
    </div>
  );
}
