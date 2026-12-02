import { useState } from 'react';
import { useParams } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Calendar, CheckCircle2, Clock, Download, Video } from 'lucide-react';
import { api } from '../lib/api';

export default function PublicSchedulePage() {
  const { token = '' } = useParams();
  const queryClient = useQueryClient();
  const [selectedSlotId, setSelectedSlotId] = useState<string>('');

  const { data, isLoading, error } = useQuery({
    queryKey: ['public-schedule', token],
    queryFn: () => api.getBookingPage(token),
    enabled: Boolean(token),
  });

  const bookMutation = useMutation({
    mutationFn: () => api.bookInterviewSlot(token, selectedSlotId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['public-schedule', token] });
    },
  });

  if (isLoading) {
    return <div className="min-h-screen flex items-center justify-center text-slate-500">Loading schedule...</div>;
  }

  if (error || !data) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <div className="bg-white rounded-xl border border-slate-200 p-8 max-w-md text-center">
          <h1 className="text-xl font-bold text-slate-900 mb-2">Invalid Booking Link</h1>
          <p className="text-sm text-slate-500">This interview link is invalid or has expired.</p>
        </div>
      </div>
    );
  }

  const apiBase = import.meta.env.VITE_API_URL || '/api/v1';

  return (
    <div className="min-h-screen bg-slate-50 flex items-center justify-center p-6">
      <div className="max-w-xl w-full bg-white rounded-2xl border border-slate-200 p-8 shadow-sm">
        <p className="text-xs font-bold uppercase tracking-wider text-indigo-600 mb-1">{data.company_name}</p>
        <h1 className="text-2xl font-extrabold text-slate-900 mb-1">1:1 Interview Scheduling</h1>
        <p className="text-sm text-slate-500 mb-6">
          Hi <strong>{data.candidate_name}</strong> — role: <strong>{data.job_title}</strong>
        </p>

        {data.status === 'scheduled' ? (
          <div className="p-6 rounded-xl bg-emerald-50 border border-emerald-200 space-y-4">
            <div className="flex items-center gap-2 text-emerald-800 font-bold">
              <CheckCircle2 size={20} /> Your 1-on-1 Interview is Confirmed!
            </div>
            <div className="text-sm text-emerald-900 space-y-1">
              <div className="flex items-center gap-2">
                <Clock size={15} />
                <span>
                  {data.scheduled_start ? new Date(data.scheduled_start).toLocaleString() : ''} ({data.timezone})
                </span>
              </div>
              {data.meeting_link && (
                <div className="flex items-center gap-2">
                  <Video size={15} />
                  <a
                    href={data.meeting_link}
                    target="_blank"
                    rel="noreferrer"
                    className="underline font-medium"
                  >
                    {data.meeting_link}
                  </a>
                </div>
              )}
            </div>
            <a
              href={`${apiBase}/public/schedule/${token}/ics`}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-emerald-700 text-white text-sm font-semibold"
            >
              <Download size={15} /> Download Calendar Invite (.ics)
            </a>
          </div>
        ) : (
          <div className="space-y-4">
            <h2 className="text-sm font-semibold text-slate-700 flex items-center gap-2">
              <Calendar size={16} /> Choose an available 1-on-1 time slot
            </h2>
            {data.available_slots.length === 0 ? (
              <p className="text-sm text-slate-500 p-4 bg-slate-50 rounded-lg">
                No open slots are currently available. Please contact the recruiting team.
              </p>
            ) : (
              <div className="space-y-2">
                {data.available_slots.map((slot) => (
                  <button
                    key={slot.id}
                    type="button"
                    onClick={() => setSelectedSlotId(slot.id)}
                    className={`w-full text-left p-4 rounded-xl border transition ${
                      selectedSlotId === slot.id
                        ? 'border-indigo-600 bg-indigo-50/70'
                        : 'border-slate-200 hover:border-indigo-300'
                    }`}
                  >
                    <div className="font-semibold text-sm text-slate-900">
                      {new Date(slot.start_time).toLocaleString()} – {new Date(slot.end_time).toLocaleTimeString()}
                    </div>
                    <div className="text-xs text-slate-500 mt-0.5">
                      Interviewer: {slot.interviewer_name} · Timezone: {slot.timezone}
                    </div>
                  </button>
                ))}
              </div>
            )}

            {bookMutation.error && (
              <p className="text-xs text-rose-600">
                {bookMutation.error instanceof Error ? bookMutation.error.message : 'Booking failed'}
              </p>
            )}

            <button
              type="button"
              disabled={!selectedSlotId || bookMutation.isPending}
              onClick={() => bookMutation.mutate()}
              className="w-full py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-white font-semibold text-sm disabled:opacity-50"
            >
              {bookMutation.isPending ? 'Confirming Slot...' : 'Confirm Private 1:1 Interview'}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
