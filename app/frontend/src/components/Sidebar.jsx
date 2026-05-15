import React from 'react';
import { 
  Plus, 
  LayoutDashboard, 
  History, 
  BrainCircuit 
} from 'lucide-react';
import { clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';

function cn(...inputs) {
  return twMerge(clsx(inputs));
}

export default function Sidebar({ view, VIEWS, onSetView, onReset }) {
  return (
    <aside className="w-72 bg-white border-r border-slate-200 flex flex-col p-6 sticky top-0 h-screen">
      <div className="flex items-center gap-3 mb-10 px-2">
        <div className="w-10 h-10 bg-indigo-600 rounded-xl flex items-center justify-center text-white shadow-lg shadow-indigo-200">
          <BrainCircuit size={24} />
        </div>
        <h1 className="font-extrabold text-xl tracking-tight text-slate-800">Hiring AI</h1>
      </div>

      <button 
        onClick={onReset}
        className="flex items-center gap-3 bg-indigo-600 hover:bg-indigo-700 text-white font-bold py-3.5 px-4 rounded-2xl transition-all shadow-md shadow-indigo-100 mb-8 active:scale-95"
      >
        <Plus size={20} />
        <span>New Campaign</span>
      </button>

      <nav className="flex-1 space-y-2">
        <p className="text-[11px] font-bold text-slate-400 uppercase tracking-widest mb-4 px-2">Navigation</p>
        <SidebarItem 
          icon={<LayoutDashboard size={20} />} 
          label="Dashboard" 
          active={view === VIEWS.PIPELINE} 
          onClick={() => onSetView(VIEWS.PIPELINE)}
        />
        <SidebarItem 
          icon={<History size={20} />} 
          label="Past Recruits" 
          active={view === VIEWS.HISTORY}
          onClick={() => onSetView(VIEWS.HISTORY)}
        />
      </nav>

      <div className="mt-auto pt-6 border-t border-slate-100">
        <div className="bg-slate-50 p-4 rounded-2xl">
          <p className="text-xs font-semibold text-slate-500 mb-1">Standard Edition</p>
          <p className="text-[10px] text-slate-400">© 2026 Enterprise Recruitment</p>
        </div>
      </div>
    </aside>
  );
}

function SidebarItem({ icon, label, active = false, onClick }) {
  return (
    <button 
      onClick={onClick}
      className={cn(
        "w-full flex items-center gap-4 px-4 py-3.5 rounded-2xl font-bold transition-all text-left",
        active ? "bg-indigo-50 text-indigo-600" : "text-slate-500 hover:bg-slate-50 hover:text-slate-700"
      )}>
      {icon}
      <span>{label}</span>
    </button>
  );
}
