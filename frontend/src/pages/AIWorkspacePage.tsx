import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Bot, Mic, Sparkles } from 'lucide-react';
import { AssistantPage } from './AssistantPage';
import { VoiceAgentPage } from './VoiceAgentPage';

type WorkspaceMode = 'chat' | 'voice';

export const AIWorkspacePage: React.FC<{ initialMode?: WorkspaceMode }> = ({
  initialMode = 'chat',
}) => {
  const [searchParams, setSearchParams] = useSearchParams();
  const modeParam = searchParams.get('mode');
  const [mode, setMode] = useState<WorkspaceMode>(
    modeParam === 'voice' || initialMode === 'voice' ? 'voice' : 'chat'
  );

  useEffect(() => {
    if (modeParam === 'voice') setMode('voice');
    else if (modeParam === 'chat') setMode('chat');
  }, [modeParam]);

  const switchMode = (nextMode: WorkspaceMode) => {
    setMode(nextMode);
    const nextParams = new URLSearchParams(searchParams);
    nextParams.set('mode', nextMode);
    setSearchParams(nextParams, { replace: true });
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200 bg-white px-5 py-3.5 shadow-card">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-propnexa-50 text-propnexa-700">
            <Sparkles className="h-5 w-5" />
          </div>
          <div>
            <h1 className="font-display text-lg font-bold text-slate-900">
              Admin AI Workspace
            </h1>
            <p className="text-xs text-slate-500">
              Full agency CRM, inventory RAG, lead qualification, and real-time voice sessions.
            </p>
          </div>
        </div>

        <div className="inline-flex rounded-xl border border-slate-200 bg-slate-100 p-1">
          <button
            type="button"
            onClick={() => switchMode('chat')}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-1.5 text-xs font-semibold transition ${
              mode === 'chat'
                ? 'bg-white text-propnexa-700 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Bot className="h-4 w-4" />
            Chat Mode
          </button>
          <button
            type="button"
            onClick={() => switchMode('voice')}
            className={`inline-flex items-center gap-2 rounded-lg px-4 py-1.5 text-xs font-semibold transition ${
              mode === 'voice'
                ? 'bg-white text-propnexa-700 shadow-sm'
                : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            <Mic className="h-4 w-4" />
            Voice Mode
          </button>
        </div>
      </div>

      {mode === 'chat' ? <AssistantPage /> : <VoiceAgentPage />}
    </div>
  );
};
