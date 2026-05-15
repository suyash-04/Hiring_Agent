import React from 'react';
import { ClipboardCheck, ArrowRight, Loader2 } from 'lucide-react';

export default function SetupStage({ campaign, setCampaign, onLaunch, loading }) {
  return (
    <div className="glass-card p-10">
      <h3 className="text-2xl font-bold mb-8 flex items-center gap-3">
        <div className="w-8 h-8 bg-indigo-100 rounded-lg flex items-center justify-center text-indigo-600">
          <ClipboardCheck size={20} />
        </div>
        Job Configuration
      </h3>
      <form onSubmit={onLaunch} className="space-y-6">
        <div className="grid grid-cols-2 gap-6">
          <Input 
            label="Job Title" 
            placeholder="e.g. Senior Frontend Developer" 
            value={campaign.title} 
            onChange={e => setCampaign({...campaign, title: e.target.value})}
          />
          <Input 
            label="Company Name" 
            placeholder="e.g. Acme Tech" 
            value={campaign.company} 
            onChange={e => setCampaign({...campaign, company: e.target.value})}
          />
        </div>
        <div>
          <label className="block text-sm font-bold text-slate-600 mb-2">Technical Requirements</label>
          <textarea 
            className="w-full h-48 bg-white border border-slate-200 rounded-2xl p-4 focus:ring-4 focus:ring-indigo-50 focus:border-indigo-500 transition-all text-sm outline-none"
            placeholder="Describe the role requirements in a paragraph or list..."
            value={campaign.requirements}
            onChange={e => setCampaign({...campaign, requirements: e.target.value})}
          />
          <p className="text-[10px] text-slate-400 mt-2 italic">Tip: You can paste a list of requirements or describe them in plain English.</p>
        </div>
        <button 
          disabled={loading}
          className="w-full primary-gradient text-white font-bold py-4 rounded-2xl shadow-lg shadow-indigo-100 flex items-center justify-center gap-2 hover:opacity-90 active:scale-[0.98] transition-all disabled:opacity-50"
        >
          {loading ? <Loader2 className="animate-spin" /> : <>Launch AI Architect <ArrowRight size={20} /></>}
        </button>
      </form>
    </div>
  );
}

function Input({ label, placeholder, value, onChange }) {
  return (
    <div className="flex flex-col gap-2">
      <label className="text-sm font-bold text-slate-600">{label}</label>
      <input 
        className="bg-white border border-slate-200 rounded-xl px-4 py-3 focus:ring-4 focus:ring-indigo-50 focus:border-indigo-500 transition-all outline-none"
        placeholder={placeholder}
        value={value}
        onChange={onChange}
      />
    </div>
  );
}
