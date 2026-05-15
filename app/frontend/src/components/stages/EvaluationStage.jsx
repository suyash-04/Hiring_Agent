import React from 'react';
import { BrainCircuit, CalendarCheck } from 'lucide-react';

export default function EvaluationStage({ onScheduleInterviews }) {
  return (
    <div className="glass-card p-12 text-center">
      <div className="w-24 h-24 bg-emerald-100 text-emerald-600 rounded-full flex items-center justify-center mx-auto mb-8 animate-pulse">
        <BrainCircuit size={48} />
      </div>
      <h3 className="text-3xl font-black mb-4">Screening Finished</h3>
      <p className="text-slate-500 mb-12">The AI has analyzed all resumes against your criteria.</p>
      
      <button 
        onClick={onScheduleInterviews}
        className="primary-gradient text-white px-12 py-5 rounded-2xl font-black text-lg shadow-xl shadow-indigo-100 hover:scale-105 active:scale-95 transition-all flex items-center gap-4 mx-auto"
      >
        <CalendarCheck size={24} /> Generate Interview Schedule
      </button>
    </div>
  );
}
