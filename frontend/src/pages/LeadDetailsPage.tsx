import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  Brain,
  Building2,
  CalendarCheck,
  CheckCircle2,
  Clock,
  Edit,
  ExternalLink,
  History,
  Info,
  Loader2,
  Mail,
  MapPin,
  MessageSquare,
  Phone,
  Plus,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  User,
  UserCheck,
  UserPlus,
} from 'lucide-react';
import { Card } from '../components/Card';
import { EmptyState } from '../components/EmptyState';
import { LeadAssignModal } from '../components/LeadAssignModal';
import { LeadFormModal } from '../components/LeadFormModal';
import { ScoreRing } from '../components/ScoreRing';
import { LeadCategoryBadge } from '../components/StatusBadge';
import { WhatsAppIcon } from '../components/WhatsAppIcon';
import {
  formatInrPrice,
  PropertyDetailsModal,
  resolvePropertyImageUrl,
} from '../components/PropertyDetailsModal';
import { apiClient } from '../services/api';
import { useAuth } from '../contexts/AuthContext';
import type {
  CommunicationMessageItem,
  CommunicationTemplateItem,
  Lead,
  LeadDetails,
  LeadIntelligenceItem,
  LeadScoreHistoryItem,
  LeadStatus,
  PropertyItem,
  PropertyMatchScore,
} from '../types';

const STATUS_OPTIONS: { value: LeadStatus; label: string }[] = [
  { value: 'new', label: 'New Inquiry' },
  { value: 'contacted', label: 'Contacted' },
  { value: 'qualified', label: 'Qualified Buyer' },
  { value: 'site_visit', label: 'Site Visit' },
  { value: 'negotiation', label: 'Negotiation' },
  { value: 'converted', label: 'Converted' },
  { value: 'lost', label: 'Lost' },
];

function formatTimeAgo(dateString: string): string {
  try {
    const normalized =
      dateString && !/[zZ]|[+-]\d{2}:\d{2}$/.test(dateString)
        ? `${dateString.replace(' ', 'T')}Z`
        : dateString;
    const date = new Date(normalized);
    const now = new Date();
    const diffSecs = Math.max(0, Math.floor((now.getTime() - date.getTime()) / 1000));
    if (diffSecs < 60) return 'Just now';
    if (diffSecs < 3600) return `${Math.floor(diffSecs / 60)}m ago`;
    if (diffSecs < 86400) return `${Math.floor(diffSecs / 3600)}h ago`;
    if (diffSecs < 604800) return `${Math.floor(diffSecs / 86400)}d ago`;
    return date.toLocaleDateString('en-IN', { month: 'short', day: 'numeric', year: 'numeric' });
  } catch {
    return dateString;
  }
}

export const LeadDetailsPage: React.FC = () => {
  const { leadId } = useParams<{ leadId?: string }>();
  const navigate = useNavigate();
  const { user } = useAuth();
  const isAdminOrManager = user?.role === 'admin' || user?.role === 'sales_manager';

  const [leads, setLeads] = useState<Lead[]>([]);
  const [details, setDetails] = useState<LeadDetails | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);

  // Note addition
  const [newNote, setNewNote] = useState('');
  const [savingNote, setSavingNote] = useState(false);
  const [noteError, setNoteError] = useState<string | null>(null);

  // Property Matching
  const [propertyMatches, setPropertyMatches] = useState<PropertyMatchScore[]>([]);
  const [loadingMatches, setLoadingMatches] = useState(false);
  const [refreshingMatches, setRefreshingMatches] = useState(false);
  const [selectedPropertyForModal, setSelectedPropertyForModal] = useState<PropertyItem | null>(null);

  // Phase 8: Lead Intelligence & Score History
  const [intelligence, setIntelligence] = useState<LeadIntelligenceItem | null>(null);
  const [scoreHistory, setScoreHistory] = useState<LeadScoreHistoryItem[]>([]);
  const [loadingIntel, setLoadingIntel] = useState(false);
  const [recalculatingIntel, setRecalculatingIntel] = useState(false);

  // Modals
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [isAssignModalOpen, setIsAssignModalOpen] = useState(false);

  // Phase 9: Lead Communications & Buyer Consent
  const [leadComms, setLeadComms] = useState<CommunicationMessageItem[]>([]);
  const [commTemplates, setCommTemplates] = useState<CommunicationTemplateItem[]>([]);
  const [commChannel, setCommChannel] = useState<'whatsapp' | 'email'>('whatsapp');
  const [commMsgType, setCommMsgType] = useState<'template' | 'text'>('template');
  const [commTemplateId, setCommTemplateId] = useState<string>('');
  const [commSubject, setCommSubject] = useState('');
  const [commBody, setCommBody] = useState('');
  const [sendingComm, setSendingComm] = useState(false);
  const [commFeedback, setCommFeedback] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [savingConsent, setSavingConsent] = useState(false);

  const fetchLeadComms = async (targetId: number) => {
    try {
      const [commResp, tpls] = await Promise.all([
        apiClient.getCommunications({ lead_id: targetId, limit: 25 }),
        apiClient.getCommunicationTemplates(),
      ]);
      setLeadComms(commResp.items || []);
      setCommTemplates(tpls || []);
    } catch {
      setLeadComms([]);
    }
  };

  const handleToggleConsent = async (
    field: 'whatsapp_opt_in' | 'email_opt_in' | 'opted_out',
    value: boolean
  ) => {
    if (!details?.lead) return;
    setSavingConsent(true);
    setCommFeedback(null);
    try {
      const updated = await apiClient.updateLead(details.lead.id, { [field]: value } as any);
      setDetails((prev) => (prev ? { ...prev, lead: updated } : null));
      setCommFeedback({ type: 'success', text: 'Buyer consent preferences updated.' });
    } catch (err) {
      setCommFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Unable to update consent preferences.',
      });
    } finally {
      setSavingConsent(false);
    }
  };

  const handleSendDirectComm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!details?.lead) return;
    setSendingComm(true);
    setCommFeedback(null);
    try {
      const tpl = commTemplates.find((t) => String(t.id) === commTemplateId);
      if (commChannel === 'whatsapp') {
        const res = await apiClient.sendWhatsAppMessage({
          lead_id: details.lead.id,
          message_type: commMsgType,
          body: commBody.trim() || undefined,
          template_id: commMsgType === 'template' && tpl ? tpl.id : undefined,
          template_name:
            commMsgType === 'template'
              ? tpl?.provider_template_name || tpl?.name || 'propnexa_welcome'
              : undefined,
        });
        setCommFeedback({
          type: res.status === 'failed' ? 'error' : 'success',
          text:
            res.status === 'failed'
              ? `WhatsApp failed: ${res.error_message || 'Provider error'}`
              : `WhatsApp ${res.status} (${res.recipient_address})`,
        });
      } else {
        const res = await apiClient.sendEmailMessage({
          lead_id: details.lead.id,
          subject: commSubject.trim() || 'PropNexa Property Advisory',
          body: commBody.trim(),
          template_id: tpl?.id,
        });
        setCommFeedback({
          type: res.status === 'failed' ? 'error' : 'success',
          text:
            res.status === 'failed'
              ? `Email failed: ${res.error_message || 'Provider error'}`
              : `Email ${res.status} (${res.recipient_address})`,
        });
      }
      setCommBody('');
      setCommSubject('');
      await fetchProfile(details.lead.id);
    } catch (err) {
      setCommFeedback({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to send message.',
      });
    } finally {
      setSendingComm(false);
    }
  };

  const fetchIntelligence = async (targetId: number) => {
    setLoadingIntel(true);
    try {
      const [intelResp, histResp] = await Promise.all([
        apiClient.getLeadIntelligence(targetId),
        apiClient.getLeadScoreHistory(targetId),
      ]);
      setIntelligence(intelResp);
      setScoreHistory(histResp);
    } catch {
      setIntelligence(null);
      setScoreHistory([]);
    } finally {
      setLoadingIntel(false);
    }
  };

  const handleRecalculateIntelligence = async () => {
    if (!details?.lead?.id) return;
    setRecalculatingIntel(true);
    try {
      const updated = await apiClient.recalculateLeadIntelligence(details.lead.id);
      setIntelligence(updated);
      const hist = await apiClient.getLeadScoreHistory(details.lead.id);
      setScoreHistory(hist);
      const full = await apiClient.getLeadDetails(details.lead.id);
      setDetails(full);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to recalculate score.');
    } finally {
      setRecalculatingIntel(false);
    }
  };

  const fetchMatches = async (targetId: number) => {
    setLoadingMatches(true);
    try {
      const resp = await apiClient.getLeadPropertyMatches(targetId, 25);
      setPropertyMatches(resp.matches || []);
    } catch {
      setPropertyMatches([]);
    } finally {
      setLoadingMatches(false);
    }
  };

  const handleRefreshMatches = async () => {
    if (!details?.lead?.id) return;
    setRefreshingMatches(true);
    try {
      const resp = await apiClient.refreshLeadPropertyMatches(details.lead.id, 25);
      setPropertyMatches(resp.matches || []);
      const full = await apiClient.getLeadDetails(details.lead.id);
      setDetails(full);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to refresh matches');
    } finally {
      setRefreshingMatches(false);
    }
  };

  const fetchProfile = async (targetId: number) => {
    setLoading(true);
    setError(null);
    try {
      const full = await apiClient.getLeadDetails(targetId);
      setDetails(full);
      void fetchMatches(targetId);
      void fetchIntelligence(targetId);
      void fetchLeadComms(targetId);
    } catch (err) {
      setDetails(null);
      setError(err instanceof Error ? err.message : 'Unable to fetch lead dossier.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const init = async () => {
      try {
        const allLeads = await apiClient.getLeads();
        setLeads(allLeads);
        const targetId = leadId ? Number(leadId) : allLeads.length > 0 ? allLeads[0].id : null;
        if (targetId && !Number.isNaN(targetId)) {
          await fetchProfile(targetId);
        } else {
          setLoading(false);
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : 'Failed to load leads list.');
        setLoading(false);
      }
    };
    void init();
  }, [leadId]);

  const handleStatusChange = async (newStatus: string) => {
    if (!details?.lead) return;
    try {
      const updated = await apiClient.updateLeadStatus(details.lead.id, newStatus);
      setDetails((prev) => (prev ? { ...prev, lead: updated } : null));
      // Re-fetch details to include the new status_changed activity
      await fetchProfile(details.lead.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update status.');
    }
  };

  const handleAddNote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newNote.trim() || !details?.lead) return;

    setSavingNote(true);
    setNoteError(null);
    try {
      const newAct = await apiClient.addLeadActivity(details.lead.id, {
        activity_type: 'note_added',
        title: 'Note logged',
        description: newNote.trim(),
      });
      setDetails((prev) => {
        if (!prev) return null;
        const acts = prev.activities ? [newAct, ...prev.activities] : [newAct];
        return { ...prev, activities: acts };
      });
      setNewNote('');
    } catch (err) {
      setNoteError(err instanceof Error ? err.message : 'Failed to record note.');
    } finally {
      setSavingNote(false);
    }
  };

  const lead = details?.lead || null;
  const activities = details?.activities || [];

  const phoneVal = lead?.phone_number || lead?.phone;
  const whatsappVal = lead?.whatsapp_number || phoneVal;
  const cleanPhone = whatsappVal ? whatsappVal.replace(/[^\d]/g, '') : '';

  return (
    <div className="space-y-6">
      {/* Top Navigation & Lead Selector */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <button
          type="button"
          onClick={() => navigate('/admin/leads')}
          className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-card hover:bg-slate-50"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Leads CRM
        </button>

        {leads.length > 0 && (
          <div className="flex items-center gap-2 text-xs">
            <span className="font-semibold text-slate-500">Jump to Lead:</span>
            <select
              value={lead?.id ?? ''}
              onChange={(e) => navigate(`/admin/lead-details/${e.target.value}`)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 focus:border-propnexa-500 focus:outline-none"
            >
              {leads.map((l) => (
                <option key={l.id} value={l.id}>
                  {l.full_name || l.name || `Lead #${l.id}`} — {l.preferred_bhk || 'Lead'} (
                  {l.preferred_city || 'City'})
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-xs font-medium text-red-800">
          <span>{error}</span>
        </div>
      )}

      {loading ? (
        <Card className="flex h-72 items-center justify-center">
          <div className="flex items-center gap-2.5 text-xs font-medium text-slate-500">
            <Loader2 className="h-5 w-5 animate-spin text-propnexa-600" />
            <span>Loading buyer dossier and activity history...</span>
          </div>
        </Card>
      ) : !lead || !details ? (
        <EmptyState
          icon={UserCheck}
          title="No lead selected"
          description="Select a prospect from the Leads CRM or add a new buyer inquiry."
          action={
            <button
              type="button"
              onClick={() => navigate('/admin/leads')}
              className="rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-propnexa-700"
            >
              Browse Leads CRM
            </button>
          }
        />
      ) : (
        <>
          {/* Lead Header Dossier Card */}
          <Card className="relative overflow-hidden p-6">
            <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2.5">
                  <h1 className="text-xl font-bold text-slate-900">
                    {lead.full_name || lead.name || `Lead #${lead.id}`}
                  </h1>
                  {lead.is_demo && (
                    <span className="rounded bg-purple-100 px-2 py-0.5 text-[10px] font-bold uppercase text-purple-700">
                      Demo Inquiry
                    </span>
                  )}
                  <span
                    className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-bold ${
                      (lead.lead_temperature || '').toLowerCase() === 'hot'
                        ? 'bg-rose-50 text-rose-700 border border-rose-200'
                        : (lead.lead_temperature || '').toLowerCase() === 'cold'
                        ? 'bg-sky-50 text-sky-700 border border-sky-200'
                        : 'bg-amber-50 text-amber-700 border border-amber-200'
                    }`}
                  >
                    {(lead.lead_temperature || '').toLowerCase() === 'hot'
                      ? '🔥 Hot Intent'
                      : (lead.lead_temperature || '').toLowerCase() === 'cold'
                      ? '❄️ Cold'
                      : '☀️ Warm Intent'}
                  </span>
                </div>

                <div className="flex flex-wrap items-center gap-4 text-xs text-slate-600">
                  {phoneVal && (
                    <span className="flex items-center gap-1.5">
                      <Phone className="h-3.5 w-3.5 text-slate-400" />
                      {phoneVal}
                    </span>
                  )}
                  {lead.email && (
                    <span className="flex items-center gap-1.5">
                      <Mail className="h-3.5 w-3.5 text-slate-400" />
                      {lead.email}
                    </span>
                  )}
                  <span className="flex items-center gap-1.5">
                    <MapPin className="h-3.5 w-3.5 text-slate-400" />
                    {lead.preferred_locality ? `${lead.preferred_locality}, ` : ''}
                    {lead.preferred_city || 'Bengaluru'}
                  </span>
                  <span className="flex items-center gap-1.5">
                    <Clock className="h-3.5 w-3.5 text-slate-400" />
                    Created {formatTimeAgo(lead.created_at)}
                  </span>
                </div>
              </div>

              {/* Action Buttons & Status Dropdown */}
              <div className="flex flex-wrap items-center gap-2.5">
                {cleanPhone && (
                  <a
                    href={`https://wa.me/${cleanPhone}`}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-xs font-semibold text-emerald-800 shadow-sm hover:bg-emerald-100"
                  >
                    <WhatsAppIcon className="h-4 w-4 text-emerald-600" />
                    WhatsApp
                  </a>
                )}
                {phoneVal && (
                  <a
                    href={`tel:${phoneVal}`}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-card hover:bg-slate-50"
                  >
                    <Phone className="h-3.5 w-3.5 text-slate-500" />
                    Call
                  </a>
                )}
                <button
                  type="button"
                  onClick={() => setIsEditModalOpen(true)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-card hover:bg-slate-50"
                >
                  <Edit className="h-3.5 w-3.5 text-slate-500" />
                  Edit Dossier
                </button>
                <div className="flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-700">
                  <span className="text-[11px] text-slate-400">Stage:</span>
                  <select
                    value={(lead.lead_status || 'new').toLowerCase()}
                    onChange={(e) => handleStatusChange(e.target.value)}
                    className="bg-transparent font-bold text-slate-900 focus:outline-none cursor-pointer"
                  >
                    {STATUS_OPTIONS.map((st) => (
                      <option key={st.value} value={st.value}>
                        {st.label}
                      </option>
                    ))}
                  </select>
                </div>
              </div>
            </div>
          </Card>

          {/* Main Grid: Left Dossier / Right Timeline */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            {/* Left Column: Requirements, Assigned Rep & AI Score */}
            <div className="space-y-6 lg:col-span-7">
              {/* Requirements & Budget Card */}
              <Card className="p-5">
                <div className="border-b border-slate-100 pb-3">
                  <h3 className="text-sm font-bold text-slate-900">
                    Buyer Profile & Requirements
                  </h3>
                  <p className="mt-0.5 text-xs text-slate-500">
                    Target configuration, budget threshold, and property matching criteria.
                  </p>
                </div>

                <div className="mt-4 grid grid-cols-2 gap-4 sm:grid-cols-3">
                  <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-3">
                    <span className="text-[11px] font-medium text-slate-500">Budget Range</span>
                    <p className="mt-1 text-sm font-bold text-propnexa-900">
                      {lead.budget || 'Budget Unspecified'}
                    </p>
                  </div>

                  <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-3">
                    <span className="text-[11px] font-medium text-slate-500">Configuration</span>
                    <p className="mt-1 text-sm font-bold text-slate-900">
                      {lead.preferred_bhk || 'Any BHK'}
                    </p>
                  </div>

                  <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-3">
                    <span className="text-[11px] font-medium text-slate-500">Property Type</span>
                    <p className="mt-1 text-sm font-bold text-slate-900">
                      {lead.preferred_property_type || 'Apartment'}
                    </p>
                  </div>

                  <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-3">
                    <span className="text-[11px] font-medium text-slate-500">Area Range</span>
                    <p className="mt-1 text-sm font-bold text-slate-900">
                      {lead.preferred_area_min && lead.preferred_area_max
                        ? `${lead.preferred_area_min} - ${lead.preferred_area_max} sq.ft`
                        : lead.preferred_area_min
                        ? `From ${lead.preferred_area_min} sq.ft`
                        : 'Flexible Area'}
                    </p>
                  </div>

                  <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-3">
                    <span className="text-[11px] font-medium text-slate-500">Purchase Intent</span>
                    <p className="mt-1 text-sm font-bold text-slate-900 capitalize">
                      {lead.purpose === 'invest' ? '📈 Investment' : '🏡 End-Use (Buy)'}
                    </p>
                  </div>

                  <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-3">
                    <span className="text-[11px] font-medium text-slate-500">Lead Source</span>
                    <p className="mt-1 text-sm font-bold text-slate-900 capitalize">
                      {lead.lead_source || 'Website'}
                    </p>
                  </div>
                </div>

                {lead.notes && (
                  <div className="mt-4 rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-700">
                    <span className="font-bold text-slate-900">Stated Criteria & Notes: </span>
                    <span>{lead.notes}</span>
                  </div>
                )}
              </Card>

              {/* Assigned Representative Card */}
              <Card className="flex items-center justify-between p-4">
                <div className="flex items-center gap-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-propnexa-100 text-propnexa-700 font-bold">
                    {lead.assigned_rep_name ? lead.assigned_rep_name.charAt(0) : <User className="h-5 w-5" />}
                  </div>
                  <div>
                    <h4 className="text-xs font-bold text-slate-900">
                      {lead.assigned_rep_name
                        ? `Assigned Rep: ${lead.assigned_rep_name}`
                        : 'Unassigned Representative'}
                    </h4>
                    <p className="text-[11px] text-slate-500">
                      {lead.assigned_rep_email || 'No sales representative actively assigned to this lead.'}
                    </p>
                  </div>
                </div>

                {isAdminOrManager && (
                  <button
                    type="button"
                    onClick={() => setIsAssignModalOpen(true)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-card hover:bg-slate-50"
                  >
                    <UserPlus className="h-3.5 w-3.5 text-slate-500" />
                    {lead.assigned_rep_name ? 'Reassign' : 'Assign'}
                  </button>
                )}
              </Card>

              {/* Phase 8: Advanced AI Lead Intelligence & Conversion Prediction Panel */}
              <Card className="p-5">
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between border-b border-slate-100 pb-3.5">
                  <div className="flex items-center gap-2">
                    <Brain className="h-4 w-4 text-propnexa-600" />
                    <div>
                      <h3 className="text-sm font-bold text-slate-900">
                        AI Lead Intelligence & Conversion Prediction
                      </h3>
                      <p className="text-xs text-slate-500">
                        Explainable 0–100 scoring, positive/negative drivers, missing criteria & score history
                      </p>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleRecalculateIntelligence()}
                    disabled={recalculatingIntel || loadingIntel}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-propnexa-200 bg-propnexa-50/70 px-3 py-1.5 text-xs font-semibold text-propnexa-700 hover:bg-propnexa-100 disabled:opacity-50"
                  >
                    <RefreshCw className={`h-3.5 w-3.5 ${recalculatingIntel ? 'animate-spin' : ''}`} />
                    {recalculatingIntel ? 'Recalculating...' : 'Recalculate Score'}
                  </button>
                </div>

                {loadingIntel && !intelligence ? (
                  <div className="flex h-32 items-center justify-center gap-2 text-xs text-slate-400">
                    <Loader2 className="h-4 w-4 animate-spin text-propnexa-600" />
                    Computing multi-factor intelligence profile...
                  </div>
                ) : intelligence ? (
                  <div className="mt-4 space-y-5">
                    {/* Top Summary Row: Score Ring + Conversion Estimate + Engagement */}
                    <div className="grid grid-cols-1 gap-4 sm:grid-cols-12">
                      <div className="sm:col-span-4 flex items-center gap-3 rounded-xl border border-slate-100 bg-slate-50/80 p-3.5">
                        <ScoreRing score={intelligence.score} category={intelligence.category} size={74} />
                        <div>
                          <LeadCategoryBadge category={intelligence.category} />
                          <p className="mt-1.5 text-[11px] font-medium text-slate-600">
                            Last contact:{' '}
                            <span className="font-bold text-slate-900">
                              {intelligence.engagement_indicators.last_contact_days_ago !== null
                                ? `${intelligence.engagement_indicators.last_contact_days_ago}d ago`
                                : 'Today'}
                            </span>
                          </p>
                        </div>
                      </div>

                      <div className="sm:col-span-8 rounded-xl border border-propnexa-100 bg-propnexa-50/40 p-3.5">
                        <div className="flex items-center justify-between gap-2">
                          <div className="flex items-center gap-1.5">
                            <TrendingUp className="h-4 w-4 text-propnexa-600" />
                            <span className="text-xs font-bold text-slate-900">
                              Conversion Probability
                            </span>
                          </div>
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                              intelligence.conversion_prediction.is_estimate
                                ? 'bg-amber-100 text-amber-800'
                                : 'bg-emerald-100 text-emerald-800'
                            }`}
                          >
                            {intelligence.conversion_prediction.is_estimate
                              ? 'Transparent Estimate'
                              : 'Measured Outcome'}
                          </span>
                        </div>
                        <div className="mt-1.5 flex items-baseline gap-2.5">
                          <span className="font-mono text-2xl font-bold text-propnexa-700">
                            {intelligence.conversion_prediction.percentage}%
                          </span>
                          <span className="text-[11px] text-slate-600">
                            {intelligence.conversion_prediction.prediction_label}
                          </span>
                        </div>
                        {intelligence.conversion_prediction.ml_evaluation && (
                          <p className="mt-1.5 text-[10px] text-slate-500 leading-relaxed">
                            <ShieldCheck className="inline h-3 w-3 mr-1 text-slate-400" />
                            {intelligence.conversion_prediction.ml_evaluation.status_note}
                          </p>
                        )}
                      </div>
                    </div>

                    {/* Explanation & Recommended Next Action */}
                    <div className="rounded-xl border border-slate-200 bg-white p-3.5 space-y-2 text-xs">
                      <p className="text-slate-700">
                        <strong className="text-slate-900">Score Rationale:</strong> {intelligence.explanation}
                      </p>
                      <div className="rounded-lg bg-indigo-50/70 border border-indigo-100 p-2.5 text-indigo-950">
                        <strong className="inline-flex items-center gap-1 text-indigo-800">
                          <Sparkles className="h-3.5 w-3.5" /> Recommended Next Action:
                        </strong>{' '}
                        {intelligence.recommended_next_action}
                      </div>
                    </div>

                    {/* Positive / Negative / Missing Grid */}
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                      <div className="space-y-2">
                        <h4 className="text-xs font-bold text-emerald-800">Positive Signals</h4>
                        {intelligence.positive_factors.length > 0 ? (
                          intelligence.positive_factors.map((f, idx) => (
                            <div
                              key={idx}
                              className="rounded-lg border border-emerald-200/70 bg-emerald-50/50 p-2 text-xs"
                            >
                              <div className="flex items-center justify-between font-semibold text-emerald-900">
                                <span>{f.factor}</span>
                                <span>+{f.points} pts</span>
                              </div>
                              <p className="mt-0.5 text-[11px] text-emerald-700">{f.detail}</p>
                            </div>
                          ))
                        ) : (
                          <p className="text-xs text-slate-400">No major positive signals yet.</p>
                        )}
                      </div>

                      <div className="space-y-2">
                        <h4 className="text-xs font-bold text-rose-800">Negative Signals & Missing Data</h4>
                        {intelligence.negative_factors.map((f, idx) => (
                          <div
                            key={`neg-${idx}`}
                            className="rounded-lg border border-rose-200/70 bg-rose-50/50 p-2 text-xs"
                          >
                            <div className="flex items-center justify-between font-semibold text-rose-900">
                              <span>{f.factor}</span>
                              <span>{f.points} pts</span>
                            </div>
                            <p className="mt-0.5 text-[11px] text-rose-700">{f.detail}</p>
                          </div>
                        ))}
                        {intelligence.missing_info.length > 0 ? (
                          <div className="rounded-lg border border-amber-200/80 bg-amber-50/60 p-2.5 text-xs">
                            <p className="font-semibold text-amber-900 flex items-center gap-1 mb-1">
                              <Info className="h-3.5 w-3.5 text-amber-600" />
                              Missing Information to Capture:
                            </p>
                            <ul className="list-disc pl-4 space-y-0.5 text-[11px] text-amber-800">
                              {intelligence.missing_info.map((m, idx) => (
                                <li key={idx}>{m}</li>
                              ))}
                            </ul>
                          </div>
                        ) : intelligence.negative_factors.length === 0 ? (
                          <p className="text-xs text-emerald-700 bg-emerald-50/40 rounded-lg p-2">
                            All key buyer requirements & contact fields captured.
                          </p>
                        ) : null}
                      </div>
                    </div>

                    {/* Engagement & Follow-up Performance Summary */}
                    <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 text-center">
                      <div className="rounded-xl border border-slate-100 bg-slate-50 p-2.5">
                        <span className="text-[10px] font-semibold text-slate-500">Conversations</span>
                        <p className="font-mono text-sm font-bold text-slate-900">
                          {intelligence.engagement_indicators.conversation_count} ({intelligence.engagement_indicators.user_messages} msgs)
                        </p>
                      </div>
                      <div className="rounded-xl border border-slate-100 bg-slate-50 p-2.5">
                        <span className="text-[10px] font-semibold text-slate-500">Follow-up Rate</span>
                        <p className="font-mono text-sm font-bold text-slate-900">
                          {intelligence.followup_performance.completion_rate_pct}% ({intelligence.followup_performance.completed_count}/{intelligence.followup_performance.total_followups})
                        </p>
                      </div>
                      <div className="rounded-xl border border-slate-100 bg-slate-50 p-2.5">
                        <span className="text-[10px] font-semibold text-slate-500">Overdue Tasks</span>
                        <p className={`font-mono text-sm font-bold ${intelligence.followup_performance.overdue_count > 0 ? 'text-rose-600' : 'text-slate-900'}`}>
                          {intelligence.followup_performance.overdue_count}
                        </p>
                      </div>
                      <div className="rounded-xl border border-slate-100 bg-slate-50 p-2.5">
                        <span className="text-[10px] font-semibold text-slate-500">Matched Listings</span>
                        <p className="font-mono text-sm font-bold text-propnexa-700">
                          {intelligence.property_interest_summary.matched_properties_count}
                        </p>
                      </div>
                    </div>

                    {/* Score History Timeline */}
                    {scoreHistory.length > 0 && (
                      <div className="border-t border-slate-100 pt-3">
                        <h4 className="text-xs font-bold text-slate-900 mb-2">
                          Score Progression History ({scoreHistory.length})
                        </h4>
                        <div className="space-y-1.5 max-h-40 overflow-y-auto pr-1">
                          {scoreHistory.map((h) => (
                            <div
                              key={h.id}
                              className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50/70 px-3 py-1.5 text-xs"
                            >
                              <div className="flex items-center gap-2 min-w-0">
                                <span className="font-mono font-bold text-propnexa-700">{h.score}/100</span>
                                {h.score_delta !== 0 && (
                                  <span
                                    className={`text-[10px] font-bold ${
                                      h.score_delta > 0 ? 'text-emerald-600' : 'text-rose-600'
                                    }`}
                                  >
                                    {h.score_delta > 0 ? `+${h.score_delta}` : h.score_delta}
                                  </span>
                                )}
                                <span className="rounded bg-white px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 border border-slate-200 capitalize">
                                  {h.trigger_event.replace(/_/g, ' ')}
                                </span>
                                <span className="truncate text-[11px] text-slate-500">
                                  {Math.round(h.conversion_probability * 100)}% est. prob
                                </span>
                              </div>
                              <span className="text-[10px] text-slate-400 shrink-0">
                                {formatTimeAgo(h.created_at)}
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="mt-3 text-xs text-slate-400">
                    Lead intelligence metrics unavailable. Click Recalculate Score to evaluate.
                  </p>
                )}
              </Card>

              {/* Dedicated AI Property Matches Section */}
              <Card className="p-5">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between border-b border-slate-100 pb-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <Sparkles className="h-4 w-4 text-propnexa-600" />
                      <h3 className="text-sm font-bold text-slate-900">
                        AI Recommended Properties ({propertyMatches.length})
                      </h3>
                    </div>
                    <p className="mt-0.5 text-xs text-slate-500">
                      Ranked against buyer budget, location, BHK, property type & area
                    </p>
                  </div>

                  <button
                    type="button"
                    onClick={() => void handleRefreshMatches()}
                    disabled={refreshingMatches || loadingMatches}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-propnexa-200 bg-propnexa-50/60 px-3 py-1.5 text-xs font-semibold text-propnexa-700 hover:bg-propnexa-100 disabled:opacity-50"
                  >
                    <RefreshCw
                      className={`h-3.5 w-3.5 ${refreshingMatches ? 'animate-spin' : ''}`}
                    />
                    {refreshingMatches ? 'Refreshing...' : 'Refresh Matches'}
                  </button>
                </div>

                {loadingMatches ? (
                  <div className="flex h-36 items-center justify-center gap-2 text-xs text-slate-400">
                    <Loader2 className="h-4 w-4 animate-spin text-propnexa-600" />
                    Finding matching properties in active inventory...
                  </div>
                ) : propertyMatches.length === 0 ? (
                  <div className="py-8 text-center">
                    <Building2 className="mx-auto h-8 w-8 text-slate-300" />
                    <p className="mt-2 text-xs font-semibold text-slate-700">
                      No matching properties found
                    </p>
                    <p className="text-[11px] text-slate-400 max-w-sm mx-auto mt-1">
                      No active listings match this buyer's preferences. Check back once new listings are added or adjust buyer criteria.
                    </p>
                  </div>
                ) : (
                  <div className="mt-4 space-y-4">
                    {propertyMatches.map((m) => {
                      const prop = m.property;
                      const scoreColor =
                        m.match_score >= 80
                          ? 'border-emerald-500 text-emerald-700 bg-emerald-50'
                          : m.match_score >= 60
                          ? 'border-propnexa-500 text-propnexa-700 bg-propnexa-50'
                          : 'border-amber-500 text-amber-700 bg-amber-50';

                      return (
                        <div
                          key={prop.id}
                          className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs transition hover:border-propnexa-300"
                        >
                          <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
                            {/* Property Info */}
                            <div className="flex gap-3.5 min-w-0 flex-1">
                              <div className="relative h-20 w-28 shrink-0 overflow-hidden rounded-lg bg-slate-100 border border-slate-200">
                                {prop.images && prop.images[0] ? (
                                  <img
                                    src={resolvePropertyImageUrl(prop.images[0].image_url)}
                                    alt={prop.property_title}
                                    className="h-full w-full object-cover"
                                  />
                                ) : (
                                  <div className="flex h-full items-center justify-center text-slate-400">
                                    <Building2 className="h-6 w-6" />
                                  </div>
                                )}
                              </div>

                              <div className="min-w-0 flex-1 space-y-1">
                                <div className="flex flex-wrap items-center gap-2">
                                  <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
                                    {prop.property_type}
                                  </span>
                                  <span className="rounded bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold text-emerald-700">
                                    {prop.property_status}
                                  </span>
                                  {prop.is_demo && (
                                    <span className="rounded bg-amber-50 px-1.5 py-0.5 text-[10px] font-semibold text-amber-700">
                                      Demo
                                    </span>
                                  )}
                                </div>

                                <h4 className="font-display text-sm font-bold text-slate-900 line-clamp-1">
                                  {prop.property_title}
                                </h4>

                                <p className="text-xs text-slate-500 flex items-center gap-1 line-clamp-1">
                                  <MapPin className="h-3 w-3 text-slate-400" />
                                  {prop.project_name} · {prop.locality}, {prop.city}
                                </p>

                                <div className="flex items-center gap-3 text-xs pt-0.5">
                                  <span className="font-bold text-propnexa-900">
                                    {formatInrPrice(prop.price)}
                                  </span>
                                  {prop.built_up_area && (
                                    <span className="text-slate-500">
                                      {prop.built_up_area} sq.ft
                                    </span>
                                  )}
                                  {prop.bhk && (
                                    <span className="text-slate-500">{prop.bhk}</span>
                                  )}
                                </div>
                              </div>
                            </div>

                            {/* Score & View Button */}
                            <div className="flex sm:flex-col items-center sm:items-end justify-between shrink-0 gap-2">
                              <div className="flex items-center gap-2">
                                <div
                                  className={`flex h-11 w-11 flex-col items-center justify-center rounded-full border-2 font-mono font-bold ${scoreColor}`}
                                >
                                  <span className="text-xs leading-none">{m.match_score}%</span>
                                  <span className="text-[8px] uppercase tracking-tighter">
                                    Match
                                  </span>
                                </div>
                                <div className="text-right sm:block hidden">
                                  <p className="text-[11px] font-semibold text-slate-700">
                                    {m.compatibility_tier}
                                  </p>
                                </div>
                              </div>

                              <button
                                type="button"
                                onClick={() => setSelectedPropertyForModal(prop)}
                                className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-propnexa-50 hover:border-propnexa-300 hover:text-propnexa-700"
                              >
                                View Listing
                                <ExternalLink className="h-3 w-3" />
                              </button>
                            </div>
                          </div>

                          {/* Explanation and Criteria Breakdown */}
                          <div className="mt-3 rounded-lg border border-slate-100 bg-slate-50/80 p-2.5 text-xs">
                            <p className="text-slate-700 font-medium">{m.explanation}</p>

                            <div className="mt-2 flex flex-wrap gap-1.5">
                              {m.matching_criteria.map((crit, idx) => (
                                <span
                                  key={`match-${idx}`}
                                  className="inline-flex items-center gap-1 rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-800 border border-emerald-200"
                                >
                                  <CheckCircle2 className="h-3 w-3 text-emerald-600" />
                                  {crit}
                                </span>
                              ))}

                              {m.unmatched_criteria.map((crit, idx) => (
                                <span
                                  key={`unmatch-${idx}`}
                                  className="inline-flex items-center gap-1 rounded-md bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-800 border border-amber-200"
                                >
                                  <AlertTriangle className="h-3 w-3 text-amber-600" />
                                  {crit}
                                </span>
                              ))}
                            </div>
                          </div>
                        </div>
                      );
                    })}

                    <p className="text-[11px] text-slate-400 italic">
                      Disclaimer: Match scores are algorithmically computed against available agency inventory. Property specifications and prices are subject to developer confirmation.
                    </p>
                  </div>
                )}
              </Card>

              {/* Linked Site Visits & Summaries */}
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <Card className="p-4">
                  <div className="flex items-center gap-2 border-b border-slate-100 pb-2.5">
                    <CalendarCheck className="h-4 w-4 text-propnexa-600" />
                    <h4 className="text-xs font-bold text-slate-900">
                      Site Visits ({details.appointments.length})
                    </h4>
                  </div>
                  <div className="mt-3 space-y-2">
                    {details.appointments.length > 0 ? (
                      details.appointments.map((appt) => (
                        <div
                          key={appt.id}
                          className="rounded-lg border border-slate-100 bg-slate-50 p-2 text-xs"
                        >
                          <p className="font-semibold text-slate-800">
                            {appt.scheduled_date} at {appt.scheduled_time}
                          </p>
                          <p className="text-slate-500">{appt.topic || 'Property Walkthrough'}</p>
                        </div>
                      ))
                    ) : (
                      <p className="text-xs text-slate-400">No site visits scheduled yet.</p>
                    )}
                  </div>
                </Card>

                <Card className="p-4">
                  <div className="flex items-center gap-2 border-b border-slate-100 pb-2.5">
                    <MessageSquare className="h-4 w-4 text-propnexa-600" />
                    <h4 className="text-xs font-bold text-slate-900">
                      Call Summaries ({details.summaries.length})
                    </h4>
                  </div>
                  <div className="mt-3 space-y-2">
                    {details.summaries.length > 0 ? (
                      details.summaries.map((sum) => (
                        <div
                          key={sum.id}
                          className="rounded-lg border border-slate-100 bg-slate-50 p-2 text-xs"
                        >
                          <p className="font-semibold text-slate-800">
                            {sum.next_action || 'Client Follow-up'}
                          </p>
                          <p className="text-[10px] text-slate-500">
                            {new Date(sum.created_at).toLocaleDateString()}
                          </p>
                        </div>
                      ))
                    ) : (
                      <p className="text-xs text-slate-400">No voice sessions logged yet.</p>
                    )}
                  </div>
                </Card>
              </div>
            </div>

            {/* Right Column: Interactive Activity Timeline & Notes */}
            <div className="space-y-6 lg:col-span-5">
              {/* Phase 9: WhatsApp & Email Outreach + Consent Preferences */}
              <Card className="p-4 space-y-3">
                <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
                  <div className="flex items-center gap-2">
                    <WhatsAppIcon className="h-4 w-4 text-emerald-600" />
                    <h4 className="text-xs font-bold text-slate-900">
                      WhatsApp & Email Outreach
                    </h4>
                  </div>
                  <span className="text-[10px] font-semibold text-slate-500">
                    {leadComms.length} logged
                  </span>
                </div>

                {/* Consent Toggles */}
                <div className="flex flex-wrap items-center gap-2 rounded-xl bg-slate-50 p-2.5 text-[11px]">
                  <label className="inline-flex items-center gap-1.5 font-medium text-slate-700 cursor-pointer">
                    <input
                      type="checkbox"
                      disabled={savingConsent || Boolean(lead.opted_out)}
                      checked={Boolean(lead.whatsapp_opt_in ?? true)}
                      onChange={(e) => void handleToggleConsent('whatsapp_opt_in', e.target.checked)}
                    />
                    WhatsApp Opt-In
                  </label>
                  <label className="inline-flex items-center gap-1.5 font-medium text-slate-700 cursor-pointer">
                    <input
                      type="checkbox"
                      disabled={savingConsent || Boolean(lead.opted_out)}
                      checked={Boolean(lead.email_opt_in ?? true)}
                      onChange={(e) => void handleToggleConsent('email_opt_in', e.target.checked)}
                    />
                    Email Opt-In
                  </label>
                  <label className="ml-auto inline-flex items-center gap-1.5 font-semibold text-rose-700 cursor-pointer">
                    <input
                      type="checkbox"
                      disabled={savingConsent}
                      checked={Boolean(lead.opted_out)}
                      onChange={(e) => void handleToggleConsent('opted_out', e.target.checked)}
                    />
                    Global Opt-Out
                  </label>
                </div>

                {commFeedback && (
                  <div
                    className={`rounded-lg border px-3 py-2 text-[11px] font-medium ${
                      commFeedback.type === 'success'
                        ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                        : 'border-rose-200 bg-rose-50 text-rose-800'
                    }`}
                  >
                    {commFeedback.text}
                  </div>
                )}

                <form onSubmit={handleSendDirectComm} className="space-y-2.5">
                  <div className="grid grid-cols-2 gap-1.5 rounded-xl bg-slate-100 p-1">
                    <button
                      type="button"
                      onClick={() => {
                        setCommChannel('whatsapp');
                        setCommTemplateId('');
                      }}
                      className={`inline-flex items-center justify-center gap-1.5 rounded-lg py-1.5 text-xs font-semibold ${
                        commChannel === 'whatsapp'
                          ? 'bg-white text-emerald-700 shadow-xs'
                          : 'text-slate-600'
                      }`}
                    >
                      <WhatsAppIcon className="h-3.5 w-3.5" />
                      WhatsApp
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setCommChannel('email');
                        setCommTemplateId('');
                      }}
                      className={`inline-flex items-center justify-center gap-1.5 rounded-lg py-1.5 text-xs font-semibold ${
                        commChannel === 'email'
                          ? 'bg-white text-blue-700 shadow-xs'
                          : 'text-slate-600'
                      }`}
                    >
                      <Mail className="h-3.5 w-3.5 shrink-0" />
                      Email
                    </button>
                  </div>

                  {commChannel === 'whatsapp' && (
                    <select
                      value={commMsgType}
                      onChange={(e) => setCommMsgType(e.target.value as 'template' | 'text')}
                      className="w-full rounded-xl border border-slate-200 px-2.5 py-1.5 text-xs"
                    >
                      <option value="template">Approved Template</option>
                      <option value="text">Free-form Text (24h Window)</option>
                    </select>
                  )}

                  <select
                    value={commTemplateId}
                    onChange={(e) => {
                      const val = e.target.value;
                      setCommTemplateId(val);
                      const tpl = commTemplates.find((t) => String(t.id) === val);
                      if (tpl) {
                        if (tpl.subject) setCommSubject(tpl.subject);
                        setCommBody(tpl.body);
                      }
                    }}
                    className="w-full rounded-xl border border-slate-200 px-2.5 py-1.5 text-xs"
                  >
                    <option value="">-- Optional: Apply Template --</option>
                    {commTemplates
                      .filter((t) => t.channel === commChannel)
                      .map((t) => (
                        <option key={t.id} value={t.id}>
                          {t.name}
                        </option>
                      ))}
                  </select>

                  {commChannel === 'email' && (
                    <input
                      type="text"
                      required
                      value={commSubject}
                      onChange={(e) => setCommSubject(e.target.value)}
                      placeholder="Email subject..."
                      className="w-full rounded-xl border border-slate-200 px-2.5 py-1.5 text-xs"
                    />
                  )}

                  <textarea
                    rows={2}
                    required={commChannel === 'email' || commMsgType === 'text'}
                    value={commBody}
                    onChange={(e) => setCommBody(e.target.value)}
                    placeholder={
                      commChannel === 'whatsapp'
                        ? 'Message or template preview...'
                        : 'Write email body...'
                    }
                    className="w-full rounded-xl border border-slate-200 p-2 text-xs"
                  />

                  <div className="flex justify-end">
                    <button
                      type="submit"
                      disabled={sendingComm || Boolean(lead.opted_out)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                    >
                      {sendingComm ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Send className="h-3 w-3" />
                      )}
                      <span>Send {commChannel === 'whatsapp' ? 'WhatsApp' : 'Email'}</span>
                    </button>
                  </div>
                </form>

                {leadComms.length > 0 && (
                  <div className="max-h-48 space-y-2 overflow-y-auto border-t border-slate-100 pt-2.5">
                    {leadComms.slice(0, 6).map((c) => (
                      <div
                        key={c.id}
                        className="rounded-lg border border-slate-100 bg-slate-50 p-2 text-[11px]"
                      >
                        <div className="flex items-center justify-between font-semibold">
                          <span className="inline-flex items-center gap-1 uppercase text-slate-700">
                            {c.channel === 'whatsapp' ? (
                              <WhatsAppIcon className="h-3 w-3 text-emerald-600" />
                            ) : (
                              <Mail className="h-3 w-3 shrink-0 text-blue-600" />
                            )}
                            {c.channel} · {c.direction}
                          </span>
                          <span className="rounded bg-white px-1.5 py-0.5 text-[10px] text-slate-600 border border-slate-200">
                            {c.status}
                          </span>
                        </div>
                        {c.subject && <p className="font-semibold text-slate-800">{c.subject}</p>}
                        <p className="text-slate-600 line-clamp-2">{c.body}</p>
                      </div>
                    ))}
                  </div>
                )}
              </Card>

              {/* Add Note Section */}
              <Card className="p-4">
                <div className="flex items-center gap-2 border-b border-slate-100 pb-2.5">
                  <Plus className="h-4 w-4 text-propnexa-600" />
                  <h4 className="text-xs font-bold text-slate-900">Add Activity / Follow-up Note</h4>
                </div>

                {noteError && (
                  <div className="mt-2 text-xs font-medium text-red-600">{noteError}</div>
                )}

                <form onSubmit={handleAddNote} className="mt-3 space-y-3">
                  <textarea
                    rows={3}
                    required
                    value={newNote}
                    onChange={(e) => setNewNote(e.target.value)}
                    placeholder="Log a client conversation, site visit feedback, or next action..."
                    className="block w-full rounded-xl border border-slate-200 p-2.5 text-xs text-slate-900 placeholder:text-slate-400 focus:border-propnexa-500 focus:outline-none focus:ring-1 focus:ring-propnexa-500"
                  />
                  <div className="flex justify-end">
                    <button
                      type="submit"
                      disabled={savingNote || !newNote.trim()}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-3.5 py-1.5 text-xs font-semibold text-white shadow-sm hover:bg-propnexa-700 disabled:opacity-50"
                    >
                      {savingNote ? (
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      ) : (
                        <Send className="h-3 w-3" />
                      )}
                      <span>Post Note</span>
                    </button>
                  </div>
                </form>
              </Card>

              {/* Activity Timeline Card */}
              <Card className="p-5">
                <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                  <div className="flex items-center gap-2">
                    <History className="h-4 w-4 text-propnexa-600" />
                    <h3 className="text-sm font-bold text-slate-900">Audit & Activity Timeline</h3>
                  </div>
                  <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-bold text-slate-600">
                    {activities.length} Events
                  </span>
                </div>

                <div className="mt-4 flow-root">
                  {activities.length === 0 ? (
                    <p className="text-xs text-slate-400">No activity events recorded yet.</p>
                  ) : (
                    <ul className="-mb-6">
                      {activities.map((act, actIdx) => (
                        <li key={act.id}>
                          <div className="relative pb-6">
                            {actIdx !== activities.length - 1 ? (
                              <span
                                className="absolute left-3.5 top-3.5 -ml-px h-full w-0.5 bg-slate-200"
                                aria-hidden="true"
                              />
                            ) : null}
                            <div className="relative flex items-start space-x-3">
                              {/* Node Icon */}
                              <div
                                className={`flex h-7 w-7 items-center justify-center rounded-full ring-4 ring-white ${
                                  act.activity_type === 'lead_created'
                                    ? 'bg-purple-100 text-purple-700'
                                    : act.activity_type === 'status_changed'
                                    ? 'bg-blue-100 text-blue-700'
                                    : act.activity_type === 'rep_assigned'
                                    ? 'bg-emerald-100 text-emerald-700'
                                    : act.activity_type === 'note_added'
                                    ? 'bg-amber-100 text-amber-700'
                                    : 'bg-slate-100 text-slate-700'
                                }`}
                              >
                                {act.activity_type === 'lead_created' ? (
                                  <Sparkles className="h-3.5 w-3.5" />
                                ) : act.activity_type === 'status_changed' ? (
                                  <Clock className="h-3.5 w-3.5" />
                                ) : act.activity_type === 'rep_assigned' ? (
                                  <UserCheck className="h-3.5 w-3.5" />
                                ) : (
                                  <MessageSquare className="h-3.5 w-3.5" />
                                )}
                              </div>

                              <div className="min-w-0 flex-1">
                                <div>
                                  <div className="text-xs font-bold text-slate-900">{act.title}</div>
                                  <p className="mt-0.5 text-[10px] text-slate-400">
                                    {act.user_name ? `${act.user_name} · ` : ''}
                                    {formatTimeAgo(act.created_at)}
                                  </p>
                                </div>
                                {act.description && (
                                  <div className="mt-1.5 rounded-lg border border-slate-100 bg-slate-50/70 p-2 text-xs text-slate-700">
                                    {act.description}
                                  </div>
                                )}
                              </div>
                            </div>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </Card>
            </div>
          </div>

          {/* Edit Dossier Modal */}
          <LeadFormModal
            isOpen={isEditModalOpen}
            onClose={() => setIsEditModalOpen(false)}
            onSaved={(updated) => {
              setDetails((prev) => (prev ? { ...prev, lead: updated } : null));
              setIsEditModalOpen(false);
              void fetchProfile(updated.id);
            }}
            initialLead={lead}
          />

          {/* Assign Representative Modal */}
          <LeadAssignModal
            isOpen={isAssignModalOpen}
            lead={lead}
            onClose={() => setIsAssignModalOpen(false)}
            onAssigned={(updated) => {
              setDetails((prev) => (prev ? { ...prev, lead: updated } : null));
              setIsAssignModalOpen(false);
              void fetchProfile(updated.id);
            }}
          />

          {/* Property Details Modal */}
          <PropertyDetailsModal
            property={selectedPropertyForModal}
            canEdit={false}
            onClose={() => setSelectedPropertyForModal(null)}
            onPropertyUpdated={(updated) => setSelectedPropertyForModal(updated)}
            onSelectProperty={(sim) => setSelectedPropertyForModal(sim)}
          />
        </>
      )}
    </div>
  );
};
