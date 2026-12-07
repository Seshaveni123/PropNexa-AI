import React, { useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  BookOpen,
  Bot,
  Building2,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Columns,
  Flame,
  Info,
  Loader2,
  MapPin,
  RefreshCw,
  Ruler,
  Send,
  Sparkles,
  User,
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
  resolvePropertyImageUrl,
} from '../components/PropertyDetailsModal';
import { ScoreRing } from '../components/ScoreRing';
import { LeadCategoryBadge } from '../components/StatusBadge';
import { useAuth } from '../contexts/AuthContext';
import { apiClient } from '../services/api';
import type {
  ConversationMessage,
  LeadContextSchema,
  PropertyItem,
} from '../types';

const REAL_ESTATE_SUGGESTIONS = [
  'Find 3 BHK apartments in Whitefield under ₹2 Cr',
  'What luxury 4 BHK villas or penthouses are available in Bengaluru?',
  'Compare Prestige Palms and Hiranandani Estate',
  'What are the RERA booking guidelines and construction milestone payment plans?',
  'Qualify buyer: Rohan Verma, +91 98765 43210, looking for ready-to-move 3 BHK in Whitefield with ₹1.8 Cr budget',
];

export const AssistantPage: React.FC = () => {
  const { user } = useAuth();
  const [sessionId, setSessionId] = useState<string>(() => `re-session-${Date.now()}`);
  const [messages, setMessages] = useState<ConversationMessage[]>([
    {
      id: 1,
      session_id: 'initial',
      role: 'assistant',
      content: `Welcome to **PropNexa AI Real Estate Assistant**! 🏢✨\n\nI am connected to **${
        user?.agency_name || 'your agency'
      }** inventory and verified knowledge base.\n\nI can help you:\n- **Discover properties** matching budget, BHK, locality, and amenities\n- **Qualify buyer requirements** and sync automatically to CRM\n- **Compare properties** side-by-side\n- **Retrieve official documentation** on RERA guidelines, price sheets, and brochures`,
      created_at: new Date().toISOString(),
    },
  ]);
  const [inputText, setInputText] = useState<string>('');
  const [isSending, setIsSending] = useState<boolean>(false);
  const [leadContext, setLeadContext] = useState<LeadContextSchema | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Property modal and comparison modal states
  const [activeProperty, setActiveProperty] = useState<PropertyItem | null>(null);
  const [comparisonProperties, setComparisonProperties] = useState<PropertyItem[]>([]);
  const [isComparing, setIsComparing] = useState<boolean>(false);
  const [expandedSources, setExpandedSources] = useState<Record<number, boolean>>({});

  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, isSending]);

  const handleStartNewSession = () => {
    const newId = `re-session-${Date.now()}`;
    setSessionId(newId);
    setLeadContext(null);
    setErrorMsg(null);
    setMessages([
      {
        id: Date.now(),
        session_id: newId,
        role: 'assistant',
        content: `New session started. How can I assist you with **${
          user?.agency_name || 'your agency'
        }** listings or buyer leads today?`,
        created_at: new Date().toISOString(),
      },
    ]);
  };

  const handleSendMessage = async (textToSend: string) => {
    const text = textToSend.trim();
    if (!text || isSending) return;

    setErrorMsg(null);
    const userMsg: ConversationMessage = {
      id: Date.now(),
      session_id: sessionId,
      role: 'user',
      content: text,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setInputText('');
    setIsSending(true);

    try {
      const resp = await apiClient.chat({
        session_id: sessionId,
        message: text,
        channel: 'text',
      });

      const assistantMsg: ConversationMessage = {
        id: Date.now() + 1,
        session_id: resp.session_id || sessionId,
        role: 'assistant',
        content: resp.reply,
        tools_used: resp.tools_used,
        retrieved_sources: resp.retrieved_sources,
        embedded_properties: resp.embedded_properties,
        created_at: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, assistantMsg]);
      if (resp.lead_context) {
        setLeadContext(resp.lead_context);
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Assistant request failed.';
      setErrorMsg(msg);
      const fallbackMsg: ConversationMessage = {
        id: Date.now() + 1,
        session_id: sessionId,
        role: 'assistant',
        content: `⚠️ **Service Notice:** Unable to reach AI orchestrator: ${msg}\n\nPlease check network or system settings.`,
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, fallbackMsg]);
    } finally {
      setIsSending(false);
    }
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void handleSendMessage(inputText);
  };

  const handleToggleCompare = (property: PropertyItem) => {
    setComparisonProperties((prev) => {
      const exists = prev.some((p) => p.id === property.id);
      if (exists) {
        return prev.filter((p) => p.id !== property.id);
      }
      if (prev.length >= 3) {
        return [...prev.slice(1), property];
      }
      return [...prev, property];
    });
  };

  const toggleSourceExpand = (msgId: number) => {
    setExpandedSources((prev) => ({ ...prev, [msgId]: !prev[msgId] }));
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="AI Real Estate Assistant"
        description="Conversational property intelligence, buyer qualification, side-by-side comparison, and RAG knowledge retrieval."
        actions={
          <div className="flex items-center gap-2.5">
            <span className="inline-flex items-center gap-1.5 rounded-md bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-700 ring-1 ring-inset ring-emerald-600/20">
              <Building2 className="h-3.5 w-3.5" />
              {user?.agency_name || 'Agency Isolated'}
            </span>
            <button
              type="button"
              onClick={handleStartNewSession}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50 transition"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              New Session
            </button>
          </div>
        }
      />

      {errorMsg && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-800">
          {errorMsg}
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Main Chat Stream */}
        <div className="flex flex-col rounded-2xl border border-slate-200 bg-white shadow-sm lg:col-span-8 xl:col-span-8 overflow-hidden h-[750px]">
          {/* Messages scroll pane */}
          <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5 bg-slate-50/50">
            {messages.map((msg) => {
              const isAssistant = msg.role === 'assistant';
              return (
                <div
                  key={msg.id}
                  className={`flex gap-3 sm:gap-4 ${
                    isAssistant ? 'items-start' : 'items-start flex-row-reverse'
                  }`}
                >
                  <div
                    className={`flex h-8 w-8 sm:h-9 sm:w-9 shrink-0 items-center justify-center rounded-xl text-xs font-semibold shadow-sm ${
                      isAssistant
                        ? 'bg-propnexa-600 text-white shadow-propnexa-600/20'
                        : 'bg-slate-800 text-white'
                    }`}
                  >
                    {isAssistant ? <Bot className="h-4 w-4 sm:h-5 sm:w-5" /> : <User className="h-4 w-4" />}
                  </div>

                  <div className={`space-y-2.5 max-w-[85%] ${isAssistant ? '' : 'text-right'}`}>
                    <div
                      className={`rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-sm ${
                        isAssistant
                          ? 'bg-white border border-slate-200 text-slate-800'
                          : 'bg-propnexa-600 text-white'
                      }`}
                    >
                      <FormattedMessage content={msg.content} />

                      {/* Tool usage tags */}
                      {isAssistant && msg.tools_used && msg.tools_used.length > 0 && (
                        <div className="mt-3 flex flex-wrap items-center gap-1.5 border-t border-slate-100 pt-2 text-[11px] text-slate-500 font-mono">
                          <Wrench className="h-3 w-3 text-propnexa-600" />
                          <span>Tools executed:</span>
                          {msg.tools_used.map((t, idx) => (
                            <span
                              key={idx}
                              className="rounded bg-slate-100 px-1.5 py-0.5 text-slate-700 font-sans"
                            >
                              {t}
                            </span>
                          ))}
                        </div>
                      )}
                    </div>

                    {/* Embedded Property Cards */}
                    {isAssistant &&
                      msg.embedded_properties &&
                      msg.embedded_properties.length > 0 && (
                        <div className="space-y-2 pt-1 text-left">
                          <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700">
                            <Building2 className="h-3.5 w-3.5 text-propnexa-600" />
                            <span>Recommended Agency Inventory ({msg.embedded_properties.length})</span>
                          </div>
                          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                            {msg.embedded_properties.map((prop) => {
                              const isSelectedForCompare = comparisonProperties.some(
                                (cp) => cp.id === prop.id
                              );
                              return (
                                <div
                                  key={prop.id}
                                  className="group rounded-xl border border-slate-200 bg-white p-3 shadow-sm hover:border-propnexa-400 hover:shadow-md transition flex flex-col justify-between"
                                >
                                  <div>
                                    <div className="relative aspect-[16/9] w-full overflow-hidden rounded-lg bg-slate-100 mb-2.5">
                                      {prop.images && prop.images.length > 0 ? (
                                        <img
                                          src={resolvePropertyImageUrl(prop.images[0].image_url)}
                                          alt={prop.property_title}
                                          className="h-full w-full object-cover group-hover:scale-105 transition duration-300"
                                        />
                                      ) : (
                                        <div className="flex h-full w-full items-center justify-center text-slate-400">
                                          <Building2 className="h-8 w-8" />
                                        </div>
                                      )}
                                      <div className="absolute top-2 left-2 rounded bg-black/60 backdrop-blur-sm px-2 py-0.5 text-[10px] font-semibold text-white">
                                        {prop.bhk}
                                      </div>
                                      <div className="absolute bottom-2 right-2 rounded bg-propnexa-600 px-2 py-0.5 text-xs font-bold text-white shadow">
                                        {formatInrPrice(prop.price)}
                                      </div>
                                    </div>

                                    <h4 className="text-xs font-bold text-slate-900 line-clamp-1">
                                      {prop.property_title}
                                    </h4>
                                    <p className="text-[11px] text-slate-500 line-clamp-1">
                                      {prop.project_name ? `${prop.project_name} • ` : ''}
                                      {prop.developer_name}
                                    </p>

                                    <div className="mt-2 flex items-center justify-between text-[11px] text-slate-600 border-t border-slate-100 pt-2">
                                      <span className="flex items-center gap-1">
                                        <MapPin className="h-3 w-3 text-slate-400" />
                                        {prop.locality}, {prop.city}
                                      </span>
                                      {prop.built_up_area && (
                                        <span className="flex items-center gap-1">
                                          <Ruler className="h-3 w-3 text-slate-400" />
                                          {prop.built_up_area} sqft
                                        </span>
                                      )}
                                    </div>
                                  </div>

                                  <div className="mt-3 flex items-center gap-2 pt-2 border-t border-slate-100">
                                    <button
                                      type="button"
                                      onClick={() => setActiveProperty(prop)}
                                      className="flex-1 rounded-lg bg-slate-100 px-2.5 py-1.5 text-[11px] font-semibold text-slate-700 hover:bg-slate-200 transition text-center"
                                    >
                                      View Details
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => handleToggleCompare(prop)}
                                      className={`rounded-lg px-2.5 py-1.5 text-[11px] font-semibold transition ${
                                        isSelectedForCompare
                                          ? 'bg-propnexa-600 text-white'
                                          : 'border border-slate-200 text-slate-700 hover:bg-slate-50'
                                      }`}
                                    >
                                      {isSelectedForCompare ? 'Added' : 'Compare'}
                                    </button>
                                  </div>
                                </div>
                              );
                            })}
                          </div>
                        </div>
                      )}

                    {/* Source Attribution Pills */}
                    {isAssistant &&
                      msg.retrieved_sources &&
                      msg.retrieved_sources.length > 0 && (
                        <div className="rounded-xl border border-slate-200 bg-white p-3 text-left space-y-2">
                          <button
                            type="button"
                            onClick={() => toggleSourceExpand(msg.id)}
                            className="flex w-full items-center justify-between text-xs font-semibold text-slate-700 hover:text-slate-900"
                          >
                            <span className="flex items-center gap-1.5 text-propnexa-700">
                              <BookOpen className="h-3.5 w-3.5" />
                              Knowledge Base Citations ({msg.retrieved_sources.length} sources)
                            </span>
                            {expandedSources[msg.id] ? (
                              <ChevronUp className="h-3.5 w-3.5 text-slate-400" />
                            ) : (
                              <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
                            )}
                          </button>

                          {expandedSources[msg.id] && (
                            <div className="space-y-2 pt-1">
                              {msg.retrieved_sources.map((src, sIdx) => (
                                <div
                                  key={sIdx}
                                  className="rounded-lg bg-slate-50 p-2.5 text-xs border border-slate-100 space-y-1"
                                >
                                  <div className="flex items-center justify-between font-semibold text-slate-800">
                                    <span className="font-mono text-[11px] text-propnexa-700 truncate max-w-[200px]">
                                      📄 {src.document_name}
                                    </span>
                                    <span className="text-[10px] text-slate-500">
                                      Match: {(src.score * 100).toFixed(1)}%
                                    </span>
                                  </div>
                                  <p className="text-[11px] text-slate-600 line-clamp-3 leading-relaxed">
                                    "{src.excerpt}"
                                  </p>
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                  </div>
                </div>
              );
            })}

            {isSending && (
              <div className="flex items-center gap-3 text-xs text-slate-500 font-medium">
                <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-propnexa-600 text-white shadow-sm animate-pulse">
                  <Bot className="h-4 w-4" />
                </div>
                <div className="flex items-center gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-2.5 shadow-sm">
                  <Loader2 className="h-4 w-4 animate-spin text-propnexa-600" />
                  <span>Searching agency inventory & analyzing requirements...</span>
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Prompt Suggestions */}
          <div className="border-t border-slate-100 bg-white px-4 py-2.5 overflow-x-auto">
            <div className="flex items-center gap-2 min-w-max">
              <span className="text-[11px] font-semibold text-slate-400 flex items-center gap-1">
                <Sparkles className="h-3 w-3 text-propnexa-600" /> Suggestions:
              </span>
              {REAL_ESTATE_SUGGESTIONS.map((sug, sIdx) => (
                <button
                  key={sIdx}
                  type="button"
                  onClick={() => void handleSendMessage(sug)}
                  disabled={isSending}
                  className="rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs text-slate-700 hover:border-propnexa-300 hover:bg-propnexa-50/50 transition disabled:opacity-50"
                >
                  {sug.length > 40 ? `${sug.slice(0, 40)}...` : sug}
                </button>
              ))}
            </div>
          </div>

          {/* Input form */}
          <form
            onSubmit={handleSubmit}
            className="flex items-center gap-2 border-t border-slate-200 bg-white p-3 sm:p-4"
          >
            <input
              type="text"
              value={inputText}
              onChange={(e) => setInputText(e.target.value)}
              placeholder="Ask about properties, compare projects, or qualify buyer requirements..."
              disabled={isSending}
              className="flex-1 rounded-xl border border-slate-200 bg-slate-50 px-4 py-2.5 text-sm text-slate-900 placeholder-slate-400 focus:border-propnexa-500 focus:bg-white focus:outline-none transition"
            />
            <button
              type="submit"
              disabled={!inputText.trim() || isSending}
              className="inline-flex h-10 w-10 items-center justify-center rounded-xl bg-propnexa-600 text-white shadow-sm hover:bg-propnexa-700 disabled:opacity-50 transition"
              title="Send message"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        </div>

        {/* Right Sidebar: Conversational Buyer Qualification & Comparison Drawer */}
        <div className="space-y-6 lg:col-span-4 xl:col-span-4">
          {/* Comparison Tray if any properties are selected */}
          {comparisonProperties.length > 0 && (
            <Card className="border-propnexa-200 bg-propnexa-50/40 space-y-3">
              <div className="flex items-center justify-between">
                <h3 className="text-xs font-bold uppercase tracking-wider text-propnexa-800 flex items-center gap-1.5">
                  <Columns className="h-3.5 w-3.5 text-propnexa-600" />
                  Compare Tray ({comparisonProperties.length}/3)
                </h3>
                <button
                  type="button"
                  onClick={() => setComparisonProperties([])}
                  className="text-[11px] text-slate-400 hover:text-slate-600"
                >
                  Clear
                </button>
              </div>

              <div className="space-y-1.5">
                {comparisonProperties.map((cp) => (
                  <div
                    key={cp.id}
                    className="flex items-center justify-between rounded-lg bg-white p-2 text-xs border border-slate-200"
                  >
                    <span className="font-semibold text-slate-800 truncate max-w-[160px]">
                      {cp.property_title}
                    </span>
                    <span className="font-mono text-propnexa-700 font-bold">
                      {formatInrPrice(cp.price)}
                    </span>
                  </div>
                ))}
              </div>

              <button
                type="button"
                onClick={() => setIsComparing(true)}
                className="w-full rounded-lg bg-propnexa-600 py-2 text-xs font-bold text-white shadow hover:bg-propnexa-700 transition"
              >
                Launch Side-by-Side Comparison
              </button>
            </Card>
          )}

          {/* Live Buyer Qualification Card */}
          <Card className="space-y-4">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-2">
                <Flame className="h-4 w-4 text-amber-500" />
                Live Buyer Intelligence
              </h3>
              {leadContext?.lead_category && (
                <LeadCategoryBadge category={leadContext.lead_category} />
              )}
            </div>

            {leadContext ? (
              <div className="space-y-4 text-xs">
                {/* Score & Temperature */}
                <div className="flex items-center justify-between rounded-xl bg-slate-50 p-3 border border-slate-100">
                  <div className="space-y-0.5">
                    <span className="text-[11px] text-slate-500">Qualification Score</span>
                    <div className="text-lg font-extrabold text-slate-900">
                      {leadContext.lead_score ?? 0}
                      <span className="text-xs font-medium text-slate-400">/100</span>
                    </div>
                  </div>
                  <ScoreRing
                    score={leadContext.lead_score ?? 0}
                    category={leadContext.lead_category ?? 'WARM'}
                    size={50}
                  />
                </div>

                {/* Extracted Details */}
                <div className="space-y-2 border-t border-slate-100 pt-3">
                  <div className="flex justify-between">
                    <span className="text-slate-500">Buyer Name:</span>
                    <span className="font-semibold text-slate-800">{leadContext.name || 'Anonymous'}</span>
                  </div>
                  {leadContext.phone && (
                    <div className="flex justify-between">
                      <span className="text-slate-500">Phone:</span>
                      <span className="font-mono text-slate-800">{leadContext.phone}</span>
                    </div>
                  )}
                  {leadContext.email && (
                    <div className="flex justify-between">
                      <span className="text-slate-500">Email:</span>
                      <span className="font-mono text-slate-800">{leadContext.email}</span>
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
                      <p className="rounded-lg bg-slate-50 p-2 text-slate-700 leading-relaxed font-sans">
                        {leadContext.requirements}
                      </p>
                    </div>
                  )}
                </div>

                <div className="border-t border-slate-100 pt-3">
                  <Link
                    to="/admin/leads"
                    className="flex w-full items-center justify-center gap-1.5 rounded-lg border border-slate-200 bg-white py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 transition"
                  >
                    <span>View in Leads CRM</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </div>
            ) : (
              <div className="py-6 text-center text-xs text-slate-500 space-y-2">
                <User className="h-8 w-8 mx-auto text-slate-300" />
                <p>
                  Start chatting or mention buyer requirements to automatically qualify and score the lead.
                </p>
              </div>
            )}
          </Card>

          {/* Domain Agent Guide */}
          <Card className="space-y-3 bg-slate-50/50">
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-700 flex items-center gap-1.5">
              <Info className="h-3.5 w-3.5 text-propnexa-600" />
              Agent Capabilities
            </h4>
            <ul className="space-y-2 text-xs text-slate-600">
              <li className="flex items-start gap-2">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0 mt-0.5" />
                <span>Filters only verified, non-deleted properties belonging to your agency.</span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0 mt-0.5" />
                <span>Multi-criteria search by budget, BHK, carpet area, and city.</span>
              </li>
              <li className="flex items-start gap-2">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 shrink-0 mt-0.5" />
                <span>Grounds project specs and legal queries in your uploaded knowledge base.</span>
              </li>
            </ul>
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

      {/* Side-by-Side Property Comparison Modal */}
      {isComparing && comparisonProperties.length > 0 && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-sm">
          <div className="flex max-h-[90vh] w-full max-w-5xl flex-col rounded-2xl bg-white shadow-2xl overflow-hidden">
            <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
              <div className="flex items-center gap-2.5">
                <Columns className="h-5 w-5 text-propnexa-600" />
                <h3 className="text-base font-bold text-slate-900">
                  Side-by-Side Property Comparison ({comparisonProperties.length} Properties)
                </h3>
              </div>
              <button
                type="button"
                onClick={() => setIsComparing(false)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <div className="flex-1 overflow-auto p-6">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-slate-200">
                    <th className="py-3 px-4 font-bold text-slate-400 uppercase w-48">Feature</th>
                    {comparisonProperties.map((p) => (
                      <th key={p.id} className="py-3 px-4 font-bold text-slate-900">
                        {p.property_title}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-500">Price</td>
                    {comparisonProperties.map((p) => (
                      <td key={p.id} className="py-3 px-4 font-extrabold text-propnexa-700 text-sm">
                        {formatInrPrice(p.price)}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-500">Configuration</td>
                    {comparisonProperties.map((p) => (
                      <td key={p.id} className="py-3 px-4 font-medium text-slate-800">
                        {p.bhk} • {p.property_type}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-500">Built-up / Carpet Area</td>
                    {comparisonProperties.map((p) => (
                      <td key={p.id} className="py-3 px-4 text-slate-700">
                        {p.built_up_area} sqft (Carpet: {p.carpet_area || 'N/A'} sqft)
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-500">Price / sqft</td>
                    {comparisonProperties.map((p) => (
                      <td key={p.id} className="py-3 px-4 text-slate-700 font-mono">
                        {p.price_per_sqft ? `₹${p.price_per_sqft.toLocaleString()}/sqft` : 'N/A'}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-500">Location</td>
                    {comparisonProperties.map((p) => (
                      <td key={p.id} className="py-3 px-4 text-slate-700">
                        {p.locality}, {p.city}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-500">Possession & Furnishing</td>
                    {comparisonProperties.map((p) => (
                      <td key={p.id} className="py-3 px-4 text-slate-700">
                        {p.possession_status || 'Ready'} • {p.furnishing_status || 'Unfurnished'}
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-500">Developer</td>
                    {comparisonProperties.map((p) => (
                      <td key={p.id} className="py-3 px-4 text-slate-700">
                        {p.developer_name} ({p.project_name || 'Individual'})
                      </td>
                    ))}
                  </tr>
                  <tr>
                    <td className="py-3 px-4 font-semibold text-slate-500">Amenities</td>
                    {comparisonProperties.map((p) => (
                      <td key={p.id} className="py-3 px-4 text-slate-700">
                        <div className="flex flex-wrap gap-1">
                          {p.amenities && p.amenities.length > 0 ? (
                            p.amenities.map((am, i) => (
                              <span
                                key={i}
                                className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] text-slate-700"
                              >
                                {am}
                              </span>
                            ))
                          ) : (
                            <span className="text-slate-400">None specified</span>
                          )}
                        </div>
                      </td>
                    ))}
                  </tr>
                </tbody>
              </table>
            </div>

            <div className="flex items-center justify-end border-t border-slate-200 bg-slate-50 px-6 py-3">
              <button
                type="button"
                onClick={() => setIsComparing(false)}
                className="rounded-lg bg-slate-800 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-900"
              >
                Close Comparison
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
