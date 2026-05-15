import React from 'react';
import { Users, CalendarCheck } from 'lucide-react';

export default function InterviewStage({ candidates, meeting }) {
  return (
    <div className="grid grid-cols-3 gap-8">
      <div className="col-span-1 space-y-4">
        <h4 className="text-sm font-black text-slate-400 uppercase tracking-widest mb-4">Shortlisted ({candidates.length})</h4>
        {candidates.map((c, i) => (
          <div key={i} className="bg-white border border-slate-200 p-5 rounded-2xl flex items-center gap-4 hover:border-emerald-400 transition-all group overflow-hidden">
            <div className="w-10 h-10 bg-slate-100 rounded-full flex-shrink-0 flex items-center justify-center text-slate-400 group-hover:bg-emerald-50 group-hover:text-emerald-500 transition-all">
              <Users size={20} />
            </div>
            <span className="font-bold text-slate-700 truncate" title={c}>{c}</span>
          </div>
        ))}
      </div>
      <div className="col-span-2">
        <div className="glass-card p-10 border-indigo-200 bg-indigo-50/30">
          <h4 className="text-xl font-bold mb-8 flex items-center gap-3">
            <CalendarCheck className="text-indigo-600" />
            Interview Logistical Details
          </h4>
          {meeting && (
            <div className="space-y-6">
              <DetailRow label="Meeting Link" value={meeting.meet_link} link />
              <DetailRow label="Start Window" value={meeting.start_time} />
              <DetailRow label="Slot Duration" value={`${meeting.time_interval} minutes`} />
              <DetailRow label="Time Zone" value={meeting.timeZone} />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

function DetailRow({ label, value, link = false }) {
  return (
    <div className="flex flex-col gap-1">
      <span className="text-[11px] font-black text-slate-400 uppercase tracking-widest">{label}</span>
      {link ? (
        <a href={value} target="_blank" rel="noreferrer" className="text-indigo-600 font-bold hover:underline truncate">
          {value}
        </a>
      ) : (
        <span className="text-slate-800 font-bold">{value}</span>
      )}
    </div>
  );
}
