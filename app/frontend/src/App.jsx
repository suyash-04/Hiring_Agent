import React, { useState, useEffect } from 'react';
import { 
  AlertCircle, 
  CheckCircle2
} from 'lucide-react';
import { clsx } from 'clsx';
import { twMerge } from 'tailwind-merge';
import { api } from './services/api';

// Components
import Sidebar from './components/Sidebar';
import LoadingOverlay from './components/LoadingOverlay';
import HistoryView from './components/HistoryView';

// Stages
import SetupStage from './components/stages/SetupStage';
import JDStage from './components/stages/JDStage';
import CollectionStage from './components/stages/CollectionStage';
import EvaluationStage from './components/stages/EvaluationStage';
import InterviewStage from './components/stages/InterviewStage';

function cn(...inputs) {
  return twMerge(clsx(inputs));
}

const STAGES = {
  SETUP: 'SETUP',
  JD: 'JD',
  COLLECTION: 'COLLECTION',
  EVALUATION: 'EVALUATION',
  INTERVIEW: 'INTERVIEW'
};

const VIEWS = {
  PIPELINE: 'PIPELINE',
  HISTORY: 'HISTORY'
};

const STAGE_ORDER = [STAGES.SETUP, STAGES.JD, STAGES.COLLECTION, STAGES.EVALUATION, STAGES.INTERVIEW];

export default function App() {
  const [view, setView] = useState(VIEWS.PIPELINE);
  const [currentStage, setCurrentStage] = useState(STAGES.SETUP);
  const [maxStageReached, setMaxStageReached] = useState(STAGES.SETUP);
  const [campaign, setCampaign] = useState({
    thread_id: null,
    title: '',
    company: '',
    requirements: '',
    jd: '',
    responses: 0,
    candidates: [],
    meeting: null,
    posted_fb: false
  });
  const [history, setHistory] = useState([]);
  const [loading, setLoading] = useState(false);
  const [loadingMessage, setLoadingMessage] = useState('');
  const [error, setError] = useState(null);
  const [successMsg, setSuccessMsg] = useState(null);

  useEffect(() => {
    if (view === VIEWS.HISTORY) {
      loadHistory();
    }
  }, [view]);

  const loadHistory = async () => {
    setLoading(true);
    setLoadingMessage('Loading recruitment history...');
    try {
      const res = await api.getThreads();
      if (res.status === 'ok') {
        setHistory(Object.entries(res.threads).map(([id, data]) => ({ id, ...data })));
      }
    } catch (err) {
      setError('Failed to load history');
    } finally {
      setLoading(false);
      setLoadingMessage('');
    }
  };

  const deleteHistoryItem = async (e, threadId) => {
    e.stopPropagation();
    if (!window.confirm('Are you sure you want to delete this recruitment?')) return;
    
    setLoading(true);
    setLoadingMessage('Deleting recruitment...');
    try {
      const res = await api.deleteThread(threadId);
      if (res.status === 'ok') {
        loadHistory();
      }
    } catch (err) {
      setError('Failed to delete recruitment');
    } finally {
      setLoading(false);
      setLoadingMessage('');
    }
  };

  const loadThread = async (threadId) => {
    setLoading(true);
    setLoadingMessage('Loading recruitment details...');
    try {
      const res = await api.getThreadDetails(threadId);
      if (res.status === 'ok') {
        const { thread, data } = res;
        setCampaign({
          thread_id: thread.thread_id,
          title: thread.job_title || thread.title,
          company: thread.company_name,
          requirements: data.requirements || '',
          jd: data.jd || '',
          responses: parseInt(data.response_count || '0'),
          candidates: data.candidates ? JSON.parse(data.candidates) : [],
          meeting: data.meeting_details ? JSON.parse(data.meeting_details) : null,
          posted_fb: false 
        });
        
        let reached = STAGES.SETUP;
        if (data.stage === 'INTERVIEW') reached = STAGES.INTERVIEW;
        else if (data.stage === 'EVALUATION') reached = STAGES.EVALUATION;
        else if (data.jd) reached = STAGES.JD;
        
        setMaxStageReached(reached);
        setCurrentStage(reached);
        setView(VIEWS.PIPELINE);
      }
    } catch (err) {
      setError('Failed to load thread details');
    } finally {
      setLoading(false);
      setLoadingMessage('');
    }
  };

  const handleCreateJob = async (e) => {
    e.preventDefault();
    setLoading(true);
    setLoadingMessage('AI Architect is crafting your Job Description...');
    setError(null);
    try {
      const res = await api.createJob({
        title: campaign.title,
        company_name: campaign.company,
        requirements: campaign.requirements,
        thread_id: campaign.thread_id
      });
      
      if (res.status === 'ok') {
        setLoadingMessage('JD created! Finalizing artifact...');
        const output = await api.getJobOutput(campaign.title, res.thread_id);
        setCampaign(prev => ({ 
          ...prev, 
          thread_id: res.thread_id,
          jd: output.output 
        }));
        setCurrentStage(STAGES.JD);
        setMaxStageReached(STAGES.JD);
      } else {
        setError(res.message || 'Failed to create job');
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
      setLoadingMessage('');
    }
  };

  const handleConfirmJD = () => {
    setCurrentStage(STAGES.COLLECTION);
    if (STAGE_ORDER.indexOf(maxStageReached) < STAGE_ORDER.indexOf(STAGES.COLLECTION)) {
      setMaxStageReached(STAGES.COLLECTION);
    }
  };

  const handleImproviseJD = async () => {
    setLoading(true);
    setLoadingMessage('AI is improvising your Job Description...');
    try {
      await api.improviseJD({
        title: campaign.title,
        company_name: campaign.company,
        requirements: campaign.requirements,
        thread_id: campaign.thread_id
      });
      const output = await api.getJobOutput(campaign.title, campaign.thread_id);
      setCampaign(prev => ({ ...prev, jd: output.output }));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
      setLoadingMessage('');
    }
  };

  const handlePostFB = async () => {
    setLoading(true);
    setLoadingMessage('Posting job to Facebook...');
    setError(null);
    setSuccessMsg(null);
    try {
      const res = await api.postFB({
        title: campaign.title,
        company_name: campaign.company,
        thread_id: campaign.thread_id
      });
      if (res.status === 'ok' && res.posted) {
        setCampaign(prev => ({ ...prev, posted_fb: true }));
        setSuccessMsg("Successfully posted to Facebook!");
        setTimeout(() => setSuccessMsg(null), 5000);
      } else {
        setError(res.message || "Failed to post to Facebook");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
      setLoadingMessage('');
    }
  };

  const handleRefreshResponses = async () => {
    setLoading(true);
    setLoadingMessage('Syncing with application forms...');
    try {
      const res = await api.countResponses({
        title: campaign.title,
        company_name: campaign.company,
        requirements: campaign.requirements,
        thread_id: campaign.thread_id
      });
      setCampaign(prev => ({ ...prev, responses: res.output.response_count }));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
      setLoadingMessage('');
    }
  };

  const handleStartEvaluation = async () => {
    setLoading(true);
    setLoadingMessage('AI is analyzing resumes and evaluating candidates...');
    try {
      await api.proceed({
        title: campaign.title,
        company_name: campaign.company,
        requirements: campaign.requirements,
        thread_id: campaign.thread_id
      });
      setCurrentStage(STAGES.EVALUATION);
      if (STAGE_ORDER.indexOf(maxStageReached) < STAGE_ORDER.indexOf(STAGES.EVALUATION)) {
        setMaxStageReached(STAGES.EVALUATION);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
      setLoadingMessage('');
    }
  };

  const handleScheduleInterviews = async () => {
    setLoading(true);
    setLoadingMessage('Scheduling interviews and notifying shortlisted candidates...');
    try {
      await api.sendInterview({
        title: campaign.title,
        company_name: campaign.company,
        requirements: campaign.requirements,
        thread_id: campaign.thread_id
      });
      setLoadingMessage('Retrieving interview schedule and meeting details...');
      const details = await api.getDetails({
        title: campaign.title,
        company_name: campaign.company,
        requirements: campaign.requirements,
        thread_id: campaign.thread_id
      });
      setCampaign(prev => ({ 
        ...prev, 
        candidates: details.candidates || [], 
        meeting: details.meeting_details 
      }));
      setCurrentStage(STAGES.INTERVIEW);
      if (STAGE_ORDER.indexOf(maxStageReached) < STAGE_ORDER.indexOf(STAGES.INTERVIEW)) {
        setMaxStageReached(STAGES.INTERVIEW);
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
      setLoadingMessage('');
    }
  };

  const reset = () => {
    setCampaign({
      thread_id: null,
      title: '',
      company: '',
      requirements: '',
      jd: '',
      responses: 0,
      candidates: [],
      meeting: null,
      posted_fb: false
    });
    setCurrentStage(STAGES.SETUP);
    setMaxStageReached(STAGES.SETUP);
    setView(VIEWS.PIPELINE);
    setError(null);
    setSuccessMsg(null);
  };

  return (
    <div className="flex min-h-screen bg-slate-50 text-slate-900 font-['Plus_Jakarta_Sans']">
      <LoadingOverlay loading={loading} message={loadingMessage} />

      <Sidebar 
        view={view} 
        VIEWS={VIEWS} 
        onSetView={setView} 
        onReset={reset} 
      />

      {/* Main Content */}
      <main className="flex-1 max-w-5xl mx-auto p-12">
        {view === VIEWS.PIPELINE ? (
          <>
            <header className="mb-12">
              <div className="flex items-center gap-3 mb-2">
                <h2 className="text-4xl font-extrabold text-slate-900 tracking-tight">
                  {campaign.title || 'Recruitment Pipeline'}
                </h2>
                {campaign.title && (
                  <span className="bg-indigo-100 text-indigo-600 px-3 py-1 rounded-full text-xs font-bold uppercase tracking-widest mt-1">
                    Active Campaign
                  </span>
                )}
              </div>
              <p className="text-slate-500 text-lg">
                {campaign.company ? `Managing talent acquisition for ${campaign.company}` : 'Scale your technical team with AI-driven precision.'}
              </p>
            </header>

            {/* Stepper */}
            <div className="flex justify-between mb-16 relative before:content-[''] before:absolute before:top-6 before:left-0 before:w-full before:h-[2px] before:bg-slate-200 before:-z-0">
              {STAGE_ORDER.map((stage, idx) => {
                const isCompleted = STAGE_ORDER.indexOf(maxStageReached) > idx;
                const isActive = stage === currentStage;
                const isReachable = STAGE_ORDER.indexOf(maxStageReached) >= idx;

                return (
                  <div 
                    key={stage} 
                    className={cn(
                      "flex flex-col items-center gap-3 relative z-10 bg-slate-50 px-4",
                      isReachable ? "cursor-pointer" : "cursor-not-allowed"
                    )}
                    onClick={() => isReachable && setCurrentStage(stage)}
                  >
                    <div className={cn(
                      "w-12 h-12 rounded-full flex items-center justify-center font-bold text-lg border-4 transition-all duration-500",
                      isCompleted && !isActive ? "bg-emerald-500 border-emerald-100 text-white" : 
                      isActive ? "bg-indigo-600 border-indigo-100 text-white scale-110 shadow-xl shadow-indigo-100" : 
                      isReachable ? "bg-white border-indigo-200 text-indigo-400" :
                      "bg-white border-slate-200 text-slate-400"
                    )}>
                      {isCompleted && !isActive ? <CheckCircle2 size={24} /> : idx + 1}
                    </div>
                    <span className={cn(
                      "text-xs font-bold uppercase tracking-widest",
                      isActive ? "text-indigo-600" : isCompleted ? "text-emerald-600" : isReachable ? "text-indigo-400" : "text-slate-400"
                    )}>
                      {stage}
                    </span>
                  </div>
                );
              })}
            </div>

            {error && (
              <div className="mb-8 p-4 bg-rose-50 border-l-4 border-rose-500 rounded-r-xl flex items-center gap-3 text-rose-700 animate-in fade-in slide-in-from-top-4 duration-300">
                <AlertCircle size={20} />
                <p className="font-semibold">{error}</p>
              </div>
            )}

            {successMsg && (
              <div className="mb-8 p-4 bg-emerald-50 border-l-4 border-emerald-500 rounded-r-xl flex items-center gap-3 text-emerald-700 animate-in fade-in slide-in-from-top-4 duration-300">
                <CheckCircle2 size={20} />
                <p className="font-semibold">{successMsg}</p>
              </div>
            )}

            {/* Stage Content */}
            <div className="animate-in fade-in slide-in-from-bottom-8 duration-700">
              {currentStage === STAGES.SETUP && (
                <SetupStage 
                  campaign={campaign} 
                  setCampaign={setCampaign} 
                  onLaunch={handleCreateJob} 
                  loading={loading} 
                />
              )}

              {currentStage === STAGES.JD && (
                <JDStage 
                  campaign={campaign} 
                  onPostFB={handlePostFB} 
                  onImprovise={handleImproviseJD} 
                  onConfirm={handleConfirmJD} 
                  loading={loading} 
                />
              )}

              {currentStage === STAGES.COLLECTION && (
                <CollectionStage 
                  responses={campaign.responses} 
                  onRefresh={handleRefreshResponses} 
                  onStartEvaluation={handleStartEvaluation} 
                  loading={loading} 
                />
              )}

              {currentStage === STAGES.EVALUATION && (
                <EvaluationStage 
                  onScheduleInterviews={handleScheduleInterviews} 
                />
              )}

              {currentStage === STAGES.INTERVIEW && (
                <InterviewStage 
                  candidates={campaign.candidates} 
                  meeting={campaign.meeting} 
                />
              )}
            </div>
          </>
        ) : (
          <HistoryView 
            history={history} 
            loading={loading} 
            onLoadThread={loadThread} 
            onDeleteItem={deleteHistoryItem} 
          />
        )}
      </main>
    </div>
  );
}
