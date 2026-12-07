import React from 'react';
import {
  AlertCircle,
  Bot,
  CheckCircle2,
  Hand,
  Loader2,
  Mic,
  Volume2,
} from 'lucide-react';
import type { VoiceLifecycleState } from '../types';

interface VoiceVisualizerProps {
  state: VoiceLifecycleState | 'thinking';
}

export const VoiceVisualizer: React.FC<VoiceVisualizerProps> = ({ state }) => {
  const isListening = state === 'listening';
  const isThinking = state === 'thinking' || state === 'processing';
  const isSpeaking = state === 'speaking';
  const isConnecting = state === 'connecting';
  const isInterrupted = state === 'interrupted';
  const isCompleted = state === 'completed';
  const isError = state === 'error';

  let label = 'Voice Studio Ready';
  if (isConnecting) label = 'Initializing Voice Stream...';
  else if (isListening) label = 'Listening to Buyer...';
  else if (isThinking) label = 'Reasoning & Querying Catalog...';
  else if (isSpeaking) label = 'Speaking Spoken Response...';
  else if (isInterrupted) label = 'Speech Interrupted by User';
  else if (isCompleted) label = 'Voice Session Concluded';
  else if (isError) label = 'Microphone / Voice Error';

  return (
    <div className="flex items-center gap-3.5">
      <div className="relative flex h-11 w-11 shrink-0 items-center justify-center">
        {(isListening || isSpeaking) && (
          <span
            className={`absolute inset-0 rounded-full animate-pulse-ring ${
              isListening ? 'bg-rose-400/50' : 'bg-propnexa-400/50'
            }`}
          />
        )}
        <div
          className={`relative flex h-10 w-10 items-center justify-center rounded-full border shadow-sm transition-all ${
            isListening
              ? 'border-rose-500 bg-rose-600 text-white'
              : isThinking
              ? 'border-propnexa-500 bg-propnexa-600 text-white'
              : isSpeaking
              ? 'border-propnexa-500 bg-gradient-to-br from-propnexa-600 to-indigo-700 text-white shadow-glow'
              : isInterrupted
              ? 'border-amber-500 bg-amber-500 text-white'
              : isCompleted
              ? 'border-emerald-500 bg-emerald-600 text-white'
              : isError
              ? 'border-rose-500 bg-rose-600 text-white'
              : 'border-slate-200 bg-white text-propnexa-600'
          }`}
        >
          {isListening ? (
            <Mic className="h-4 w-4" />
          ) : isThinking || isConnecting ? (
            <Loader2 className="h-4 w-4 animate-spin" />
          ) : isSpeaking ? (
            <Volume2 className="h-4 w-4" />
          ) : isInterrupted ? (
            <Hand className="h-4 w-4" />
          ) : isCompleted ? (
            <CheckCircle2 className="h-4 w-4" />
          ) : isError ? (
            <AlertCircle className="h-4 w-4" />
          ) : (
            <Bot className="h-4 w-4" />
          )}
        </div>
      </div>

      <div className="min-w-0">
        <div className="flex items-center gap-2">
          <span className="font-display text-sm font-bold text-slate-900">{label}</span>
          {(isListening || isSpeaking) && (
            <div className="flex h-4 items-end gap-0.5" aria-hidden="true">
              <span
                className={`h-3.5 w-1 origin-bottom rounded-full animate-eq-bar-1 ${
                  isListening ? 'bg-rose-500' : 'bg-propnexa-600'
                }`}
              />
              <span
                className={`h-5 w-1 origin-bottom rounded-full animate-eq-bar-2 ${
                  isListening ? 'bg-rose-500' : 'bg-propnexa-600'
                }`}
              />
              <span
                className={`h-2.5 w-1 origin-bottom rounded-full animate-eq-bar-3 ${
                  isListening ? 'bg-rose-500' : 'bg-propnexa-600'
                }`}
              />
              <span
                className={`h-4 w-1 origin-bottom rounded-full animate-eq-bar-2 ${
                  isListening ? 'bg-rose-500' : 'bg-propnexa-600'
                }`}
              />
            </div>
          )}
        </div>
        <p className="mt-0.5 text-xs text-slate-500">
          {isListening
            ? 'Speak naturally to inquire about properties or qualify requirements.'
            : isSpeaking
            ? 'Click Interrupt or speak to halt speech immediately.'
            : isThinking
            ? 'Gemini real estate agent reasoning through properties and knowledge base.'
            : 'Browser Web Speech API active with hands-free turn-taking.'}
        </p>
      </div>
    </div>
  );
};
