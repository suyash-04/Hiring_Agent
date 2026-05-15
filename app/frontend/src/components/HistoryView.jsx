import React from 'react';
import { History, Trash2, ChevronRight } from 'lucide-react';

export default function HistoryView({ history, loading, onLoadThread, onDeleteItem }) {
  return (
    <div className="space-y-8">
      <header className="mb-12">
        <h2 className="text-4xl font-extrabold text-slate-900 mb-3 tracking-tight">Past Recruits</h2>
        <p className="text-slate-500 text-lg">Historical recruitment campaigns and results.</p>
      </header>
      
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {history.map(item => (
          <div 
            key={item.id} 
            onClick={() => onLoadThread(item.id)}
            className="glass-card p-6 cursor-pointer hover:border-indigo-500 hover:shadow-2xl transition-all group relative"
          >
            <button 
              onClick={(e) => onDeleteItem(e, item.id)}
              className="absolute top-4 right-4 p-2 text-slate-300 hover:text-rose-500 transition-colors opacity-0 group-hover:opacity-100"
              title="Delete recruitment"
            >
              <Trash2 size={20} />
            </button>
            <div className="flex justify-between items-start mb-4 pr-8">
              <div>
                <h3 className="text-xl font-bold group-hover:text-indigo-600 transition-colors">{item.job_title || item.title}</h3>
                <p className="text-sm text-slate-500 font-medium">{item.company_name}</p>
              </div>
              <div className="bg-slate-50 px-3 py-1 rounded-full text-[10px] font-black text-slate-400 uppercase tracking-widest">
                {new Date(item.updated_at).toLocaleDateString()}
              </div>
            </div>
            <div className="flex items-center gap-2 text-indigo-600 font-bold text-xs uppercase tracking-widest">
              View Pipeline <ChevronRight size={14} />
            </div>
          </div>
        ))}
        {history.length === 0 && !loading && (
          <div className="col-span-full py-20 text-center glass-card">
            <History size={48} className="mx-auto text-slate-200 mb-4" />
            <p className="text-slate-400 font-bold">No historical campaigns found.</p>
          </div>
        )}
      </div>
    </div>
  );
}
