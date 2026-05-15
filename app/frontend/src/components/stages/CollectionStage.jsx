import React from 'react';
import { Users, Loader2 } from 'lucide-react';

export default function CollectionStage({ responses, onRefresh, onStartEvaluation, loading }) {
  return (
    <div className="glass-card p-12 text-center">
      <div className="w-20 h-20 bg-indigo-100 text-indigo-600 rounded-3xl flex items-center justify-center mx-auto mb-8 shadow-inner">
        <Users size={40} />
      </div>
      <h3 className="text-3xl font-black mb-2">Campaign Live</h3>
      <p className="text-slate-500 mb-12 max-w-sm mx-auto">We are collecting applications. Refresh to see latest counts.</p>
      
      <div className="text-8xl font-black text-slate-900 mb-16 animate-bounce tracking-tighter">
        {responses}
      </div>

      <div className="grid grid-cols-2 gap-4 max-w-md mx-auto">
        <button 
          onClick={onRefresh}
          className="bg-white border border-slate-200 py-4 rounded-2xl font-bold hover:border-slate-400 transition-all flex items-center justify-center gap-3"
        >
          <Loader2 className={loading ? "animate-spin" : ""} size={20} /> Refresh
        </button>
        <button 
          onClick={onStartEvaluation}
          className="primary-gradient text-white py-4 rounded-2xl font-bold shadow-lg shadow-indigo-100 hover:opacity-90 active:scale-95 transition-all"
        >
          Start AI Evaluation
        </button>
      </div>
    </div>
  );
}
