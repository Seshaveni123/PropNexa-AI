import React, { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  Building2,
  Clock,
  Hand,
  Headphones,
  Loader2,
  Mic,
  MicOff,
  PhoneCall,
  PhoneOff,
  Send,
  Sparkles,
  User,
  UserCheck,
  Users,
  Volume2,
  Wrench,
  X,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import { Card } from '../components/Card';
import { FormattedMessage } from '../components/FormattedMessage';
import { PageHeader } from '../components/PageHeader';
import {
  PropertyDetailsModal,
  formatInrPrice,
} from '../components/PropertyDetailsModal';
import { ScoreRing } from '../components/ScoreRing';
import { LeadCategoryBadge } from '../components/StatusBadge';
import { VoiceVisualizer } from '../components/VoiceVisualizer';
import { useAuth } from '../contexts/AuthContext';
import { useVoiceAgent } from '../hooks/useVoiceAgent';
import { useVoicePreferences } from '../hooks/useVoicePreferences';
import { apiClient } from '../services/api';
import type { PropertyItem } from '../types';

const REAL_ESTATE_VOICE_PROMPTS = [
  'What 3 BHK apartments do you have in Whitefield under ₹2 Crore?',
  'Tell me about Prestige Palms Luxury Residence and its amenities.',
  'What are the RERA booking cancellation and refund rules?',
  'I am looking for an investment villa in Bengaluru with high appreciation.',
  'Can I speak with a sales representative regarding payment plans?',
];

function formatDuration(totalSeconds: number): string {
  const mins = Math.floor(totalSeconds / 60);
  const secs = totalSeconds % 60;
  return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
}

export const VoiceAgentPage: React.FC = () => {
  const { user } = useAuth();
  const { preferences, updatePreferences } = useVoicePreferences();

  const {
    sessionId,
    lifecycleState,
    messages,
    interimTranscript,
    isMuted,
    durationSeconds,
    voiceError,
    leadContext,
    embeddedProperties,
    handoffInfo,
    startConversation,
    endConversation,
    toggleMute,
    interrupt,
    requestHandoff,
    sendMessage,
  } = useVoiceAgent(preferences);

  const [inputText, setInputText] = useState<string>('');
  const [activeProperty, setActiveProperty] = useState<PropertyItem | null>(null);
  const [showHandoffModal, setShowHandoffModal] = useState<boolean>(false);
  const [handoffReason, setHandoffReason] = useState<string>('Buyer requested human representative');
  const [handoffNotes, setHandoffNotes] = useState<string>('');
  const [submittingHandoff, setSubmittingHandoff] = useState<boolean>(false);
  const [summaryStatus, setSummaryStatus] = useState<string | null>(null);

  const transcriptEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    transcriptEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, interimTranscript, lifecycleState]);

  const isActive =
    lifecycleState === 'listening' ||
    lifecycleState === 'processing' ||
    lifecycleState === 'speaking' ||
    lifecycleState === 'interrupted';

  const handleTextSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = inputText.trim();
    if (!trimmed || lifecycleState === 'processing') return;
    setInputText('');
    await sendMessage(trimmed, 'text');
  };

  const handleHandoffSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmittingHandoff(true);
    try {
      await requestHandoff(handoffReason, handoffNotes);
      setShowHandoffModal(false);
      setHandoffNotes('');
    } finally {
      setSubmittingHandoff(false);
    }
  };

  const handleGenerateSummary = async () => {
    try {
      await apiClient.generateCallSummary(sessionId);
      setSummaryStatus('Structured call summary generated and synced to CRM.');
    } catch (err) {
      setSummaryStatus(err instanceof Error ? err.message : 'Unable to generate summary.');
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Voice Agent & Studio"
        description="Real-time conversational property intelligence, hands-free turn-taking, instant interruptions, and automated CRM sync."
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 rounded-md bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-700 ring-1 ring-inset ring-emerald-600/20">
              <Building2 className="h-3.5 w-3.5" />
              {user?.agency_name || 'Agency Isolated'}
            </span>

            {/* Conversation Controls */}
            {!isActive ? (
              <button
                type="button"
                onClick={() => void startConversation()}
                className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-bold text-white shadow-sm hover:bg-emerald-700 transition"
              >
                <PhoneCall className="h-4 w-4" />
                Start Voice Conversation
              </button>
            ) : (
              <>
                <button
                  type="button"
                  onClick={toggleMute}
                  className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition ${
                    isMuted
                      ? 'border-rose-300 bg-rose-50 text-rose-700 hover:bg-rose-100'
                      : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-50'
                  }`}
                  title={isMuted ? 'Unmute microphone' : 'Mute microphone'}
                >
                  {isMuted ? <MicOff className="h-4 w-4 text-rose-600" /> : <Mic className="h-4 w-4" />}
                  {isMuted ? 'Unmute Mic' : 'Mute Mic'}
                </button>

                {lifecycleState === 'speaking' && (
                  <button
                    type="button"
                    onClick={interrupt}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-100 transition animate-pulse"
                    title="Interrupt assistant speaking"
                  >
                    <Hand className="h-4 w-4" />
                    Interrupt
                  </button>
                )}

                <button
                  type="button"
                  onClick={() => setShowHandoffModal(true)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 transition"
                >
                  <Users className="h-4 w-4" />
                  Transfer to Human
                </button>

                <button
                  type="button"
                  onClick={() => void endConversation()}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-rose-600 px-4 py-2 text-xs font-bold text-white shadow-sm hover:bg-rose-700 transition"
                >
                  <PhoneOff className="h-4 w-4" />
                  End Call
                </button>
              </>
            )}
          </div>
        }
      />

      {/* Voice Status & Duration Banner */}
      <Card className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-slate-200 bg-gradient-to-r from-slate-50 to-white">
        <VoiceVisualizer state={lifecycleState} />

        <div className="flex flex-wrap items-center gap-4 text-xs font-medium text-slate-600">
          <div className="flex items-center gap-1.5 rounded-lg bg-slate-100 px-3 py-1.5 font-mono">
            <Clock className="h-3.5 w-3.5 text-slate-500" />
            <span className="font-bold text-slate-800">{formatDuration(durationSeconds)}</span>
          </div>

          {handoffInfo && (
            <div className="flex items-center gap-1.5 rounded-lg bg-indigo-50 px-3 py-1.5 text-indigo-800 font-semibold border border-indigo-100">
              <UserCheck className="h-3.5 w-3.5 text-indigo-600" />
              <span>
                Handoff: {handoffInfo.status === 'assigned' ? handoffInfo.assigned_rep_name : 'Pending Rep'}
              </span>
            </div>
          )}

          <div className="flex items-center gap-2 border-l border-slate-200 pl-4">
            <label className="text-[11px] text-slate-500">Auto-speak:</label>
            <input
              type="checkbox"
              checked={preferences.autoSpeak}
              onChange={(e) => updatePreferences({ autoSpeak: e.target.checked })}
              className="h-4 w-4 rounded border-slate-300 text-propnexa-600 focus:ring-propnexa-500"
            />
          </div>
        </div>
      </Card>

      {/* Voice Error Notification */}
      {voiceError && (
        <div className="flex items-center justify-between rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-900">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
            <span>{voiceError}</span>
          </div>
        </div>
      )}

      {/* Main Workspace Layout */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left / Center: Transcript Stream & Discussion Deck */}
        <div className="flex flex-col rounded-2xl border border-slate-200 bg-white shadow-sm lg:col-span-8 overflow-hidden h-[740px]">
          {/* Transcript pane */}
          <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-4 bg-slate-50/50">
            {messages.length === 0 && !interimTranscript ? (
              <div className="flex flex-col items-center justify-center h-full text-center p-6 space-y-3">
                <div className="rounded-full bg-propnexa-50 p-4 text-propnexa-600 shadow-sm">
                  <Headphones className="h-8 w-8" />
                </div>
                <h3 className="text-sm font-bold text-slate-900">Voice Assistant Ready</h3>
                <p className="text-xs text-slate-500 max-w-md leading-relaxed">
                  Click **Start Voice Conversation** to begin speaking naturally. Inquire about properties, discuss budget and location, or ask for human representative transfer at any point.
                </p>
                <div className="pt-2">
                  <button
                    type="button"
                    onClick={() => void startConversation()}
                    className="rounded-xl bg-propnexa-600 px-5 py-2.5 text-xs font-bold text-white shadow-sm hover:bg-propnexa-700 transition"
                  >
                    Start Voice Stream
                  </button>
                </div>
              </div>
            ) : (
              messages.map((msg) => {
                const isAssistant = msg.role === 'assistant';
                const isUser = msg.role === 'user';
                const isRep = msg.role === 'representative';

                return (
                  <div
                    key={msg.id}
                    className={`flex gap-3 sm:gap-4 ${
                      isUser ? 'items-start flex-row-reverse' : 'items-start'
                    }`}
                  >
                    <div
                      className={`flex h-8 w-8 sm:h-9 sm:w-9 shrink-0 items-center justify-center rounded-xl text-xs font-semibold shadow-sm ${
                        isAssistant
                          ? 'bg-propnexa-600 text-white shadow-propnexa-600/20'
                          : isRep
                          ? 'bg-indigo-600 text-white'
                          : 'bg-slate-800 text-white'
                      }`}
                    >
                      {isAssistant ? (
                        <Volume2 className="h-4 w-4" />
                      ) : isRep ? (
                        <UserCheck className="h-4 w-4" />
                      ) : (
                        <User className="h-4 w-4" />
                      )}
                    </div>

                    <div className={`space-y-2 max-w-[85%] ${isUser ? 'text-right' : 'text-left'}`}>
                      <div className="flex items-center gap-2 text-[10px] text-slate-400 font-mono">
                        <span className="font-semibold text-slate-700">
                          {msg.speaker_name || (isAssistant ? 'PropNexa AI' : 'Buyer')}
                        </span>
                        <span>•</span>
                        <span>{msg.timestamp}</span>
                      </div>

                      <div
                        className={`rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-sm ${
                          isUser
                            ? 'bg-propnexa-600 text-white'
                            : isRep
                            ? 'bg-indigo-50 border border-indigo-200 text-indigo-900 font-medium'
                            : 'bg-white border border-slate-200 text-slate-800'
                        }`}
                      >
                        <FormattedMessage content={msg.content} />

                        {isAssistant && msg.toolsUsed && msg.toolsUsed.length > 0 && (
                          <div className="mt-2.5 flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-2 text-[10px] text-slate-500 font-mono">
                            <Wrench className="h-3 w-3 text-propnexa-600" />
                            <span>Tools:</span>
                            {msg.toolsUsed.map((t, idx) => (
                              <span key={idx} className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-700">
                                {t}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })
            )}

            {/* Live interim transcript display */}
            {interimTranscript && (
              <div className="flex items-start gap-3 sm:gap-4 flex-row-reverse text-right">
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-400 text-white animate-pulse">
                  <Mic className="h-4 w-4" />
                </div>
                <div className="rounded-2xl bg-slate-200/80 px-4 py-2.5 text-sm text-slate-700 italic border border-slate-300 animate-pulse max-w-[80%]">
                  {interimTranscript}...
                </div>
              </div>
            )}

            {lifecycleState === 'processing' && (
              <div className="flex items-center gap-3 text-xs text-slate-500 font-medium">
                <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-propnexa-600 text-white shadow-sm animate-pulse">
                  <Loader2 className="h-4 w-4 animate-spin" />
                </div>
                <div className="rounded-2xl border border-slate-200 bg-white px-4 py-2 shadow-sm">
                  <span>Gemini Voice Agent reasoning & querying catalog...</span>
                </div>
              </div>
            )}
            <div ref={transcriptEndRef} />
          </div>

          {/* Prompt Suggestions Bar */}
          <div className="border-t border-slate-100 bg-white px-4 py-2 overflow-x-auto">
            <div className="flex items-center gap-2 min-w-max">
              <span className="text-[11px] font-semibold text-slate-400 flex items-center gap-1">
                <Sparkles className="h-3 w-3 text-propnexa-600" /> Voice Ideas:
              </span>
              {REAL_ESTATE_VOICE_PROMPTS.map((prompt, idx) => (
                <button
                  key={idx}
                  type="button"
                  onClick={() => void sendMessage(prompt, 'voice')}
                  disabled={lifecycleState === 'processing'}
                  className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-700 hover:border-propnexa-300 hover:bg-propnexa-50/50 transition disabled:opacity-50"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>

          {/* Manual text backup input */}
          <form
            onSubmit={handleTextSubmit}
            className="flex items-center gap-2 border-t border-slate-200 bg-white p-3 sm:p-4"
          >
            <input
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              placeholder="Or type your message here (hands-free mic or text fallback)..."
              disabled={lifecycleState === 'processing'}
              className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm text-slate-900 placeholder-slate-400 focus:border-propnexa-500 focus:bg-white focus:outline-none transition"
            />
            <button
              type="submit"
              disabled={!inputText.trim() || lifecycleState === 'processing'}
              className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-propnexa-600 text-white shadow-sm hover:bg-propnexa-700 disabled:opacity-50 transition"
              title="Send text"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        </div>

        {/* Right: Properties Discussed & Live Buyer Qualification */}
        <div className="space-y-6 lg:col-span-4">
          {/* Properties Discussed Deck */}
          <Card className="space-y-3">
            <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-800 flex items-center gap-1.5">
                <Building2 className="h-3.5 w-3.5 text-propnexa-600" />
                Properties Discussed ({embeddedProperties.length})
              </h3>
            </div>

            {embeddedProperties.length === 0 ? (
              <p className="py-4 text-center text-xs text-slate-400">
                Properties mentioned during speech will appear here with live pricing and inspection controls.
              </p>
            ) : (
              <div className="space-y-3 max-h-[300px] overflow-y-auto pr-1">
                {embeddedProperties.map((prop) => (
                  <div
                    key={prop.id}
                    className="group rounded-xl border border-slate-200 bg-slate-50/50 p-2.5 shadow-sm hover:border-propnexa-300 hover:bg-white transition flex flex-col justify-between"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-1">
                        <h4 className="text-xs font-bold text-slate-900 truncate" title={prop.property_title}>
                          {prop.property_title}
                        </h4>
                        <span className="font-mono text-xs font-bold text-propnexa-700 shrink-0">
                          {formatInrPrice(prop.price)}
                        </span>
                      </div>
                      <p className="text-[11px] text-slate-500 truncate">
                        {prop.bhk} • {prop.locality}, {prop.city}
                      </p>
                    </div>

                    <div className="mt-2.5 pt-2 border-t border-slate-100 flex items-center justify-between">
                      <span className="text-[10px] text-slate-500 font-mono">
                        {prop.built_up_area ? `${prop.built_up_area} sqft` : 'Active Listing'}
                      </span>
                      <button
                        type="button"
                        onClick={() => setActiveProperty(prop)}
                        className="rounded bg-propnexa-600 px-2 py-1 text-[10px] font-bold text-white hover:bg-propnexa-700 transition"
                      >
                        Inspect Listing
                      </button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>

          {/* Live Buyer Qualification Card */}
          <Card className="space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-amber-500" />
                Voice Buyer Intelligence
              </h3>
              {leadContext?.lead_category && (
                <LeadCategoryBadge category={leadContext.lead_category} />
              )}
            </div>

            {leadContext ? (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between rounded-xl bg-slate-50 p-3 border border-slate-100">
                  <div className="space-y-0.5">
                    <span className="text-[11px] text-slate-500">Live Qualification</span>
                    <div className="text-lg font-extrabold text-slate-900">
                      {leadContext.lead_score ?? 0}
                      <span className="text-xs font-medium text-slate-400">/100</span>
                    </div>
                  </div>
                  <ScoreRing
                    score={leadContext.lead_score ?? 0}
                    category={leadContext.lead_category ?? 'WARM'}
                    size={48}
                  />
                </div>

                <div className="space-y-2 border-t border-slate-100 pt-2">
                  <div className="flex justify-between">
                    <span className="text-slate-500">Name:</span>
                    <span className="font-semibold text-slate-800">{leadContext.name || 'Anonymous Prospect'}</span>
                  </div>
                  {leadContext.phone && (
                    <div className="flex justify-between">
                      <span className="text-slate-500">Phone:</span>
                      <span className="font-mono text-slate-800">{leadContext.phone}</span>
                    </div>
                  )}
                  {leadContext.budget && (
                    <div className="flex justify-between">
                      <span className="text-slate-500">Budget:</span>
                      <span className="font-semibold text-emerald-700">{leadContext.budget}</span>
                    </div>
                  )}
                  {leadContext.requirements && (
                    <div className="space-y-1">
                      <span className="text-slate-500">Requirements:</span>
                      <p className="rounded-lg bg-slate-50 p-2 text-slate-700 leading-relaxed text-[11px]">
                        {leadContext.requirements}
                      </p>
                    </div>
                  )}
                </div>

                <div className="border-t border-slate-100 pt-3 flex items-center gap-2">
                  <Link
                    to="/admin/leads"
                    className="flex-1 rounded-lg border border-slate-200 bg-white py-1.5 text-center text-xs font-semibold text-slate-700 hover:bg-slate-50 transition"
                  >
                    View in Leads CRM
                  </Link>
                  <button
                    type="button"
                    onClick={() => void handleGenerateSummary()}
                    className="rounded-lg bg-slate-100 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-200 transition"
                    title="Generate Call Summary"
                  >
                    Summary
                  </button>
                </div>
                {summaryStatus && (
                  <p className="text-[11px] text-emerald-600 text-center font-medium">{summaryStatus}</p>
                )}
              </div>
            ) : (
              <div className="py-6 text-center text-xs text-slate-500 space-y-2">
                <User className="h-8 w-8 mx-auto text-slate-300" />
                <p>Speak buyer preferences to automatically score and sync to CRM.</p>
              </div>
            )}
          </Card>
        </div>
      </div>

      {/* Property Details Modal */}
      {activeProperty && (
        <PropertyDetailsModal
          property={activeProperty}
          canEdit={user?.role === 'admin' || user?.role === 'sales_manager'}
          onClose={() => setActiveProperty(null)}
          onPropertyUpdated={(updated) => setActiveProperty(updated)}
        />
      )}

      {/* Human Handoff Modal */}
      {showHandoffModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-2xl border border-slate-200 space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <div className="flex items-center gap-2">
                <Users className="h-5 w-5 text-indigo-600" />
                <h3 className="text-sm font-bold text-slate-900">Transfer to Sales Representative</h3>
              </div>
              <button
                type="button"
                onClick={() => setShowHandoffModal(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleHandoffSubmit} className="space-y-4 text-xs">
              <div className="space-y-1">
                <label className="font-semibold text-slate-700">Transfer Reason</label>
                <select
                  value={handoffReason}
                  onChange={(e) => setHandoffReason(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs text-slate-900 focus:border-propnexa-500 focus:outline-none"
                >
                  <option value="Buyer requested human representative">Buyer requested human representative</option>
                  <option value="Price and discount negotiation">Price and discount negotiation</option>
                  <option value="Complex legal / RERA query">Complex legal / RERA query</option>
                  <option value="Site visit & booking scheduling">Site visit & booking scheduling</option>
                  <option value="High-value VIP prospect handoff">High-value VIP prospect handoff</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="font-semibold text-slate-700">Representative Notes (Optional)</label>
                <textarea
                  value={handoffNotes}
                  onChange={(e) => setHandoffNotes(e.target.value)}
                  rows={3}
                  placeholder="e.g., Prospect interested in ready-to-move 3 BHK in Whitefield, requesting 5% token discount..."
                  className="w-full rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-900 focus:border-propnexa-500 focus:outline-none"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowHandoffModal(false)}
                  disabled={submittingHandoff}
                  className="rounded-lg border border-slate-200 px-3.5 py-1.5 font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submittingHandoff}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-1.5 font-bold text-white shadow-sm hover:bg-indigo-700 disabled:opacity-50"
                >
                  {submittingHandoff ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : 'Confirm Transfer'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
