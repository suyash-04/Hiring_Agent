import React from 'react';
import { Loader2 } from 'lucide-react';

export default function LoadingOverlay({ loading, message }) {
  if (!loading || !message) return null;
  
  return (
    <div className="fixed inset-0 bg-slate-900/40 backdrop-blur-sm z-[100] flex items-center justify-center animate-in fade-in duration-300">
      <div className="bg-white p-8 rounded-3xl shadow-2xl flex flex-col items-center gap-4 max-w-sm w-full mx-4">
        <div className="w-16 h-16 bg-indigo-50 rounded-2xl flex items-center justify-center">
          <Loader2 className="animate-spin text-indigo-600" size={32} />
        </div>
        <div className="text-center">
          <h4 className="font-bold text-lg text-slate-800 mb-1">Processing</h4>
          <p className="text-slate-500 text-sm font-medium leading-relaxed">{message}</p>
        </div>
      </div>
    </div>
  );
}
