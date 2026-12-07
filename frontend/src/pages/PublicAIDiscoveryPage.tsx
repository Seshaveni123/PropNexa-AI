import React, { useEffect, useRef, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import {
  ArrowRight,
  Bot,
  Building2,
  Loader2,
  MapPin,
  Mic,
  MicOff,
  Send,
  Sparkles,
  Volume2,
} from 'lucide-react';
import { FormattedMessage } from '../components/FormattedMessage';
import { formatInrPrice, resolvePropertyImageUrl } from '../components/PropertyDetailsModal';
import { PublicLayout } from '../components/PublicLayout';
import { VoiceVisualizer } from '../components/VoiceVisualizer';
import { useVoicePreferences } from '../hooks/useVoicePreferences';
import { apiClient } from '../services/api';
import { defaultSttProvider, defaultTtsProvider } from '../services/voiceService';
import type { ConversationMessage, PropertyItem, VoiceLifecycleState } from '../types';

const SAMPLE_PROMPTS = [
  'I need a 3 BHK apartment in Hyderabad under ₹80 lakhs with parking.',
  'Show me ready-to-move 3 BHK residences in Bengaluru under ₹2 Cr.',
  'What plots or commercial properties are available right now?',
];

export const PublicAIDiscoveryPage: React.FC<{
  embeddedInBuyerPortal?: boolean;
  defaultMode?: 'chat' | 'voice';
}> = ({ embeddedInBuyerPortal = false, defaultMode }) => {
  const [searchParams] = useSearchParams();
  const initialQuery = searchParams.get('q') || '';
  const initialMode =
    defaultMode || (searchParams.get('mode') === 'voice' ? 'voice' : 'chat');

  const [mode, setMode] = useState<'chat' | 'voice'>(initialMode);
  const [sessionId] = useState(() => `public-re-${Date.now()}`);
  const [messages, setMessages] = useState<ConversationMessage[]>([
    {
      id: 1,
      session_id: 'initial',
      role: 'assistant',
      content:
        'Welcome to **PropNexa AI Property Discovery**! Ask me about available apartments, villas, commercial spaces, plots, budgets, or RERA details — I search live published inventory.',
      created_at: new Date().toISOString(),
    },
  ]);
  const [input, setInput] = useState(initialQuery);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Voice Mode State
  const { preferences } = useVoicePreferences();
  const [voiceState, setVoiceState] = useState<VoiceLifecycleState>('idle');
  const [voiceActive, setVoiceActive] = useState(false);
  const [isMuted, setIsMuted] = useState(false);
  const [interimText, setInterimText] = useState('');
  const voiceActiveRef = useRef(false);
  const isMutedRef = useRef(false);
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    setMode(defaultMode || (searchParams.get('mode') === 'voice' ? 'voice' : 'chat'));
  }, [defaultMode, searchParams]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, sending]);

  useEffect(() => {
    return () => {
      voiceActiveRef.current = false;
      defaultSttProvider.stop();
      defaultTtsProvider.stop();
    };
  }, []);

  const sendChatText = async (textToSend: string) => {
    const clean = textToSend.trim();
    if (!clean || sending) return;
    setError(null);
    const userMsg: ConversationMessage = {
      id: Date.now(),
      session_id: sessionId,
      role: 'user',
      content: clean,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setSending(true);
    try {
      const resp = await apiClient.publicAiChat(sessionId, clean);
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          session_id: resp.session_id,
          role: 'assistant',
          content: resp.reply,
          tools_used: resp.tools_used,
          retrieved_sources: resp.retrieved_sources,
          embedded_properties: resp.embedded_properties || [],
          created_at: new Date().toISOString(),
        },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to reach PropNexa AI right now.');
    } finally {
      setSending(false);
    }
  };

  const listenLoop = () => {
    if (!voiceActiveRef.current || isMutedRef.current) return;
    if (!defaultSttProvider.isSupported()) {
      setVoiceState('error');
      setError('Speech recognition is unavailable in this browser. You can still type below.');
      return;
    }
    setVoiceState('listening');
    defaultSttProvider.start(preferences.recognitionLang || 'en-IN', {
      onInterimResult: (t: string) => setInterimText(t),
      onFinalResult: async (finalText: string) => {
        setInterimText('');
        if (!finalText.trim()) return;
        setVoiceState('processing');
        const userMsg: ConversationMessage = {
          id: Date.now(),
          session_id: sessionId,
          role: 'user',
          content: finalText,
          created_at: new Date().toISOString(),
        };
        setMessages((prev) => [...prev, userMsg]);
        try {
          const resp = await apiClient.sendPublicVoiceMessage(sessionId, {
            message: finalText,
          });
          setMessages((prev) => [
            ...prev,
            {
              id: Date.now() + 1,
              session_id: sessionId,
              role: 'assistant',
              content: resp.reply,
              embedded_properties: resp.embedded_properties || [],
              created_at: new Date().toISOString(),
            },
          ]);
          if (preferences.autoSpeak && defaultTtsProvider.isSupported()) {
            setVoiceState('speaking');
            defaultTtsProvider.speak(resp.reply, {
              rate: preferences.speechRate,
              voiceURI: preferences.selectedVoiceURI || undefined,
              onEnd: () => {
                if (voiceActiveRef.current && !isMutedRef.current) listenLoop();
                else setVoiceState('idle');
              },
            });
          } else if (voiceActiveRef.current && !isMutedRef.current) {
            listenLoop();
          } else {
            setVoiceState('idle');
          }
        } catch (err) {
          setVoiceState('error');
          setError(err instanceof Error ? err.message : 'Voice request failed.');
        }
      },
      onError: () => {
        if (voiceActiveRef.current) setVoiceState('error');
      },
      onEnd: () => {
        if (voiceActiveRef.current && !isMutedRef.current && voiceState === 'listening') {
          setVoiceState('idle');
        }
      },
    });
  };

  const handleStartVoice = async () => {
    setError(null);
    setVoiceState('connecting');
    try {
      await apiClient.createPublicVoiceSession(sessionId);
      voiceActiveRef.current = true;
      setVoiceActive(true);
      listenLoop();
    } catch (err) {
      setVoiceState('error');
      setError(err instanceof Error ? err.message : 'Unable to start voice session.');
    }
  };

  const handleStopVoice = () => {
    voiceActiveRef.current = false;
    setVoiceActive(false);
    defaultSttProvider.stop();
    defaultTtsProvider.stop();
    setVoiceState('completed');
    setInterimText('');
  };

  const content = (
    <div className={embeddedInBuyerPortal ? 'space-y-4' : 'mx-auto max-w-6xl px-4 py-8 sm:px-6 lg:px-8 space-y-6'}>
      {/* Header + Mode Switcher */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div>
          <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-propnexa-700">
            <Sparkles className="h-3.5 w-3.5 text-amber-500" />
            Live Published Inventory & RAG Knowledge Base
          </span>
          <h1 className="mt-0.5 text-xl font-extrabold text-slate-900">
            PropNexa AI Property Discovery
          </h1>
        </div>
        <div className="flex items-center gap-1.5 rounded-xl bg-slate-100 p-1">
          <button
            type="button"
            onClick={() => setMode('chat')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold transition ${
              mode === 'chat' ? 'bg-white text-propnexa-700 shadow-xs' : 'text-slate-600'
            }`}
          >
            <Bot className="h-4 w-4" />
            AI Chat Assistant
          </button>
          <button
            type="button"
            onClick={() => setMode('voice')}
            className={`inline-flex items-center gap-1.5 rounded-lg px-4 py-2 text-xs font-bold transition ${
              mode === 'voice' ? 'bg-white text-propnexa-700 shadow-xs' : 'text-slate-600'
            }`}
          >
            <Mic className="h-4 w-4" />
            AI Voice Agent
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800">
          {error}
        </div>
      )}

      {mode === 'voice' && (
        <div className="rounded-2xl border border-slate-200 bg-slate-950 p-6 text-white flex flex-col sm:flex-row items-center justify-between gap-4">
          <div className="space-y-1">
            <p className="text-xs font-bold uppercase tracking-wider text-propnexa-300">
              Voice State: {voiceState.toUpperCase()}
            </p>
            <p className="text-sm font-semibold">
              {interimText
                ? `Hearing: "${interimText}"`
                : voiceActive
                ? 'Speak naturally about your preferred city, BHK, or budget...'
                : 'Start a live voice session to ask about published properties.'}
            </p>
          </div>
          <div className="flex items-center gap-3">
            <VoiceVisualizer state={voiceState} />
            {!voiceActive ? (
              <button
                type="button"
                onClick={() => void handleStartVoice()}
                className="inline-flex items-center gap-2 rounded-xl bg-propnexa-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-propnexa-500"
              >
                <Mic className="h-4 w-4" />
                Start Voice
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={() => {
                    isMutedRef.current = !isMuted;
                    setIsMuted(!isMuted);
                  }}
                  className="rounded-xl border border-white/25 px-3 py-2 text-xs font-semibold text-white"
                >
                  {isMuted ? <MicOff className="h-4 w-4" /> : <Volume2 className="h-4 w-4" />}
                </button>
                <button
                  type="button"
                  onClick={handleStopVoice}
                  className="rounded-xl bg-rose-600 px-4 py-2 text-xs font-bold text-white"
                >
                  End Voice
                </button>
              </>
            )}
          </div>
        </div>
      )}

      {/* Sample Prompts */}
      <div className="flex flex-wrap gap-2">
        {SAMPLE_PROMPTS.map((sp) => (
          <button
            key={sp}
            type="button"
            onClick={() => void sendChatText(sp)}
            className="rounded-full border border-slate-200 bg-white px-3.5 py-1.5 text-xs font-medium text-slate-700 hover:border-propnexa-300 hover:text-propnexa-700 shadow-xs"
          >
            {sp}
          </button>
        ))}
      </div>

      {/* Conversation Feed */}
      <div className="rounded-2xl border border-slate-200 bg-white shadow-xs flex flex-col h-[500px]">
        <div className="flex-1 overflow-y-auto p-5 space-y-4">
          {messages.map((m) => (
            <div
              key={m.id}
              className={`flex flex-col ${m.role === 'user' ? 'items-end' : 'items-start'}`}
            >
              <div
                className={`max-w-2xl rounded-2xl px-4 py-3 text-xs leading-relaxed ${
                  m.role === 'user'
                    ? 'bg-propnexa-600 text-white'
                    : 'bg-slate-100 text-slate-800'
                }`}
              >
                <FormattedMessage content={m.content} inverted={m.role === 'user'} />
              </div>

              {m.embedded_properties && m.embedded_properties.length > 0 && (
                <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 max-w-2xl w-full">
                  {m.embedded_properties.map((p: PropertyItem) => (
                    <Link
                      key={p.id}
                      to={`/properties/${p.id}`}
                      className="flex gap-3 rounded-xl border border-slate-200 bg-white p-2.5 hover:border-propnexa-400 transition shadow-xs"
                    >
                      <div className="h-16 w-20 rounded-lg bg-slate-100 overflow-hidden shrink-0">
                        {p.images?.[0] ? (
                          <img
                            src={resolvePropertyImageUrl(
                              p.images[0].image_url.replace(
                                '/api/properties/media/',
                                '/api/public/properties/media/'
                              )
                            )}
                            alt={p.property_title}
                            className="h-full w-full object-cover"
                          />
                        ) : (
                          <Building2 className="m-5 h-6 w-6 text-slate-300" />
                        )}
                      </div>
                      <div className="min-w-0 flex-1">
                        <p className="text-xs font-bold text-slate-900 truncate">
                          {p.property_title}
                        </p>
                        <p className="text-xs font-extrabold text-propnexa-700">
                          {formatInrPrice(p.price)}
                        </p>
                        <p className="flex items-center gap-1 text-[10px] text-slate-500 truncate">
                          <MapPin className="h-3 w-3" />
                          {p.locality}, {p.city}
                        </p>
                      </div>
                      <ArrowRight className="h-4 w-4 text-slate-400 self-center shrink-0" />
                    </Link>
                  ))}
                </div>
              )}
            </div>
          ))}
          {sending && (
            <div className="flex items-center gap-2 text-xs text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-propnexa-600" />
              Searching published listings & knowledge base...
            </div>
          )}
          <div ref={endRef} />
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            void sendChatText(input);
          }}
          className="border-t border-slate-100 p-3 flex items-center gap-2"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about properties, budgets, localities, or RERA details..."
            className="flex-1 rounded-xl border border-slate-200 px-3.5 py-2.5 text-xs focus:border-propnexa-500 focus:outline-hidden"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-4 py-2.5 text-xs font-bold text-white hover:bg-propnexa-700 disabled:opacity-50"
          >
            <Send className="h-4 w-4" />
            Ask AI
          </button>
        </form>
      </div>
    </div>
  );

  if (embeddedInBuyerPortal) {
    return content;
  }
  return <PublicLayout>{content}</PublicLayout>;
};
