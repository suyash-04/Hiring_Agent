import React from 'react';
import { Share2, Plus, ChevronRight, Loader2 } from 'lucide-react';
import { clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

function cn(...inputs) {
  return twMerge(clsx(inputs));
}

export default function JDStage({ campaign, onPostFB, onImprovise, onConfirm, loading }) {
  return (
    <div className="space-y-8">
      <div className="glass-card p-10 relative overflow-hidden">
        <div className="absolute top-0 right-0 w-32 h-32 bg-indigo-50 rounded-bl-full opacity-50 -z-0"></div>
        <div className="relative z-10">
          <div className="flex justify-between items-start mb-8">
            <div>
              <h3 className="text-3xl font-black text-slate-800 mb-1">{campaign.title}</h3>
              <p className="text-indigo-600 font-bold uppercase tracking-widest text-xs">{campaign.company}</p>
            </div>
            <div className="flex gap-3">
              <button 
                disabled={loading || campaign.posted_fb}
                onClick={onPostFB}
                className={cn(
                  "px-5 py-2.5 rounded-xl font-bold text-sm transition-all flex items-center gap-2",
                  campaign.posted_fb 
                    ? "bg-emerald-50 text-emerald-600 border border-emerald-200" 
                    : "bg-blue-600 text-white hover:bg-blue-700 shadow-md shadow-blue-100"
                )}
              >
                {loading ? <Loader2 className="animate-spin" size={18} /> : <Share2 size={18} />}
                {campaign.posted_fb ? "Posted to Facebook" : "Post to FB"}
              </button>
              <button 
                onClick={onImprovise}
                className="bg-white border border-slate-200 text-slate-600 px-5 py-2.5 rounded-xl font-bold text-sm hover:border-indigo-400 hover:text-indigo-600 transition-all flex items-center gap-2"
              >
                <Plus size={18} /> Improvise
              </button>
              <button 
                onClick={onConfirm}
                className="bg-indigo-600 text-white px-8 py-2.5 rounded-xl font-bold text-sm hover:bg-indigo-700 transition-all shadow-lg shadow-indigo-100 flex items-center gap-2"
              >
                Confirm <ChevronRight size={18} />
              </button>
            </div>
          </div>
          <div className="prose prose-slate max-w-none prose-headings:font-black prose-p:leading-relaxed prose-li:my-2">
            <div 
              className="whitespace-pre-wrap leading-relaxed text-slate-600 bg-slate-50/50 p-8 rounded-2xl border border-slate-100 italic" 
              dangerouslySetInnerHTML={{ __html: (campaign.jd || '').replace(/\n/g, '<br/>') }} 
            />
          </div>
        </div>
      </div>
    </div>
  );
}
