import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  ExternalLink,
  Loader2,
  Mail,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  Send,
  ShieldAlert,
  Sparkles,
  X,
} from 'lucide-react';
import { Card } from '../components/Card';
import { EmptyState } from '../components/EmptyState';
import { PageHeader } from '../components/PageHeader';
import { WhatsAppIcon } from '../components/WhatsAppIcon';
import { apiClient } from '../services/api';
import type {
  CommunicationListResponse,
  CommunicationMessageItem,
  CommunicationTemplateItem,
  Lead,
} from '../types';

const STATUS_BADGES: Record<string, string> = {
  delivered: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  read: 'bg-teal-50 text-teal-700 border-teal-200',
  sent: 'bg-blue-50 text-blue-700 border-blue-200',
  accepted_by_provider: 'bg-indigo-50 text-indigo-700 border-indigo-200',
  received: 'bg-purple-50 text-purple-700 border-purple-200',
  pending: 'bg-slate-100 text-slate-700 border-slate-200',
  pending_review: 'bg-amber-50 text-amber-800 border-amber-200',
  failed: 'bg-rose-50 text-rose-700 border-rose-200',
  blocked_opt_out: 'bg-orange-50 text-orange-800 border-orange-200',
  blocked_window: 'bg-yellow-50 text-yellow-800 border-yellow-200',
};

export const CommunicationsPage: React.FC = () => {
  const [data, setData] = useState<CommunicationListResponse | null>(null);
  const [templates, setTemplates] = useState<CommunicationTemplateItem[]>([]);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  // Filters
  const [channelTab, setChannelTab] = useState<string>('all');
  const [statusFilter, setStatusFilter] = useState<string>('all');
  const [search, setSearch] = useState<string>('');
  const [retryingId, setRetryingId] = useState<number | null>(null);

  // Compose Modal
  const [composeOpen, setComposeOpen] = useState<boolean>(false);
  const [composeChannel, setComposeChannel] = useState<'whatsapp' | 'email'>('whatsapp');
  const [selectedLeadId, setSelectedLeadId] = useState<string>('');
  const [recipientAddress, setRecipientAddress] = useState<string>('');
  const [waMessageType, setWaMessageType] = useState<'template' | 'text'>('template');
  const [selectedTemplateId, setSelectedTemplateId] = useState<string>('');
  const [subject, setSubject] = useState<string>('');
  const [body, setBody] = useState<string>('');
  const [sending, setSending] = useState<boolean>(false);
  const [composeError, setComposeError] = useState<string | null>(null);

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const effectiveChannel =
        channelTab === 'whatsapp' || channelTab === 'email' ? channelTab : undefined;
      const effectiveStatus =
        channelTab === 'pending_review'
          ? 'pending_review'
          : channelTab === 'failed'
          ? 'failed'
          : statusFilter !== 'all'
          ? statusFilter
          : undefined;

      const [commResp, tplList, leadList] = await Promise.all([
        apiClient.getCommunications({
          channel: effectiveChannel,
          status: effectiveStatus,
          search: search.trim() || undefined,
          limit: 100,
        }),
        apiClient.getCommunicationTemplates(),
        apiClient.getLeads(),
      ]);
      setData(commResp);
      setTemplates(tplList);
      setLeads(leadList);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to load communications history.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
  }, [channelTab, statusFilter]);

  const handleLeadPick = (leadIdStr: string) => {
    setSelectedLeadId(leadIdStr);
    const lead = leads.find((l) => String(l.id) === leadIdStr);
    if (!lead) return;
    if (composeChannel === 'whatsapp') {
      setRecipientAddress(lead.whatsapp_number || lead.phone_number || lead.phone || '');
    } else {
      setRecipientAddress(lead.email || '');
    }
  };

  const handleChannelSwitch = (ch: 'whatsapp' | 'email') => {
    setComposeChannel(ch);
    setSelectedTemplateId('');
    const lead = leads.find((l) => String(l.id) === selectedLeadId);
    if (lead) {
      setRecipientAddress(
        ch === 'whatsapp'
          ? lead.whatsapp_number || lead.phone_number || lead.phone || ''
          : lead.email || ''
      );
    } else {
      setRecipientAddress('');
    }
  };

  const handleTemplateSelect = (tplIdStr: string) => {
    setSelectedTemplateId(tplIdStr);
    const tpl = templates.find((t) => String(t.id) === tplIdStr);
    if (tpl) {
      if (tpl.subject) setSubject(tpl.subject);
      setBody(tpl.body);
    }
  };

  const handleRetryOrApprove = async (msg: CommunicationMessageItem) => {
    setRetryingId(msg.id);
    setError(null);
    setActionMsg(null);
    try {
      const updated = await apiClient.retryCommunicationMessage(msg.id);
      setActionMsg(
        updated.status === 'failed'
          ? `Retry attempted for #${msg.id}, provider returned error: ${updated.error_message || 'Send failed'}`
          : `Message #${msg.id} dispatched (status: ${updated.status}).`
      );
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to retry message.');
    } finally {
      setRetryingId(null);
    }
  };

  const handleSendSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSending(true);
    setComposeError(null);
    setActionMsg(null);
    try {
      const parsedLeadId = selectedLeadId ? Number(selectedLeadId) : undefined;
      const parsedTplId = selectedTemplateId ? Number(selectedTemplateId) : undefined;
      const pickedTpl = templates.find((t) => String(t.id) === selectedTemplateId);

      if (composeChannel === 'whatsapp') {
        const res = await apiClient.sendWhatsAppMessage({
          lead_id: parsedLeadId,
          to_phone: recipientAddress.trim() || undefined,
          message_type: waMessageType,
          body: body.trim() || undefined,
          template_id: waMessageType === 'template' ? parsedTplId : undefined,
          template_name:
            waMessageType === 'template'
              ? pickedTpl?.provider_template_name || pickedTpl?.name || 'propnexa_welcome'
              : undefined,
        });
        setActionMsg(
          res.status === 'failed'
            ? `WhatsApp logged as failed: ${res.error_message}`
            : `WhatsApp queued (${res.status}) to ${res.recipient_address}.`
        );
      } else {
        const res = await apiClient.sendEmailMessage({
          lead_id: parsedLeadId,
          to_email: recipientAddress.trim() || undefined,
          subject: subject.trim() || 'PropNexa Property Advisory',
          body: body.trim(),
          template_id: parsedTplId,
        });
        setActionMsg(
          res.status === 'failed'
            ? `Email logged as failed: ${res.error_message}`
            : `Email sent (${res.status}) to ${res.recipient_address}.`
        );
      }
      setComposeOpen(false);
      setBody('');
      setSubject('');
      await loadAll();
    } catch (err) {
      setComposeError(err instanceof Error ? err.message : 'Unable to send communication.');
    } finally {
      setSending(false);
    }
  };

  const messages = data?.items || [];
  const channelTemplates = templates.filter((t) => t.channel === composeChannel);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Communication Center"
        description="Unified WhatsApp Business & Email timeline, delivery tracking, rep-review queue, and buyer outreach."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Link
              to="/admin/integrations"
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 shadow-xs"
            >
              Integration Settings
              <ExternalLink className="h-3.5 w-3.5" />
            </Link>
            <button
              type="button"
              onClick={() => void loadAll()}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 shadow-xs"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
            <button
              type="button"
              onClick={() => {
                setComposeError(null);
                setComposeOpen(true);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 shadow-xs"
            >
              <Plus className="h-4 w-4" />
              Send Message
            </button>
          </div>
        }
      />

      {/* KPI Strip */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Card className="p-4">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>WhatsApp Messages</span>
            <WhatsAppIcon className="h-4 w-4 text-emerald-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">{data?.whatsapp_count ?? 0}</p>
          <p className="mt-0.5 text-[11px] text-slate-400">Inbound & outbound logs</p>
        </Card>
        <Card className="p-4">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Email Dispatches</span>
            <Mail className="h-4 w-4 text-blue-600" />
          </div>
          <p className="mt-2 text-2xl font-bold text-slate-900">{data?.email_count ?? 0}</p>
          <p className="mt-0.5 text-[11px] text-slate-400">SMTP / SendGrid / Resend</p>
        </Card>
        <Card className="p-4">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Pending Review</span>
            <Clock className="h-4 w-4 text-amber-500" />
          </div>
          <p className="mt-2 text-2xl font-bold text-amber-700">{data?.pending_count ?? 0}</p>
          <p className="mt-0.5 text-[11px] text-slate-400">Awaiting rep approval</p>
        </Card>
        <Card className="p-4">
          <div className="flex items-center justify-between text-xs font-semibold text-slate-500">
            <span>Failed / Blocked</span>
            <ShieldAlert className="h-4 w-4 text-rose-500" />
          </div>
          <p className="mt-2 text-2xl font-bold text-rose-700">{data?.failed_count ?? 0}</p>
          <p className="mt-0.5 text-[11px] text-slate-400">Retryable or opt-out</p>
        </Card>
      </div>

      {error && (
        <div className="flex items-center justify-between rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-800">
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button type="button" onClick={() => setError(null)} className="font-bold">
            Dismiss
          </button>
        </div>
      )}

      {actionMsg && (
        <div className="flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-medium text-emerald-800">
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{actionMsg}</span>
          </div>
          <button type="button" onClick={() => setActionMsg(null)} className="font-bold">
            Dismiss
          </button>
        </div>
      )}

      {/* Filter Bar */}
      <Card className="p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-1.5">
            {[
              { id: 'all', label: 'All Activity' },
              { id: 'whatsapp', label: 'WhatsApp' },
              { id: 'email', label: 'Email' },
              { id: 'pending_review', label: 'Pending Review' },
              { id: 'failed', label: 'Failed Queue' },
            ].map((tab) => (
              <button
                key={tab.id}
                type="button"
                onClick={() => setChannelTab(tab.id)}
                className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                  channelTab === tab.id
                    ? 'bg-slate-900 text-white'
                    : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') void loadAll();
                }}
                placeholder="Search buyer, recipient, text..."
                className="w-56 rounded-xl border border-slate-200 py-1.5 pl-8 pr-3 text-xs focus:border-propnexa-500 focus:outline-hidden"
              />
            </div>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700"
            >
              <option value="all">All Statuses</option>
              <option value="accepted_by_provider">Accepted by Provider</option>
              <option value="sent">Sent</option>
              <option value="delivered">Delivered</option>
              <option value="read">Read</option>
              <option value="received">Inbound Received</option>
              <option value="pending_review">Pending Review</option>
              <option value="failed">Failed</option>
              <option value="blocked_opt_out">Blocked (Opt-Out)</option>
              <option value="blocked_window">Blocked (24h Window)</option>
            </select>
            <button
              type="button"
              onClick={() => void loadAll()}
              className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Search
            </button>
          </div>
        </div>
      </Card>

      {/* Messages Timeline Table */}
      {loading ? (
        <Card className="flex h-64 items-center justify-center">
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <Loader2 className="h-5 w-5 animate-spin text-propnexa-600" />
            <span>Loading communications audit log...</span>
          </div>
        </Card>
      ) : messages.length === 0 ? (
        <EmptyState
          icon={Send}
          title="No communications recorded yet"
          description="Send a WhatsApp template or Email to a buyer, or configure your providers in Integrations."
          action={
            <button
              type="button"
              onClick={() => setComposeOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white hover:bg-propnexa-700"
            >
              <Plus className="h-4 w-4" />
              Compose First Message
            </button>
          }
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-4 py-3">Channel</th>
                  <th className="px-4 py-3">Buyer / Recipient</th>
                  <th className="px-4 py-3">Message</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Timestamp</th>
                  <th className="px-4 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {messages.map((m) => (
                  <tr key={m.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 whitespace-nowrap">
                      <div className="flex items-center gap-1.5">
                        {m.channel === 'whatsapp' ? (
                          <span className="inline-flex items-center gap-1 rounded-md bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-700">
                            <WhatsAppIcon className="h-3.5 w-3.5" />
                            WhatsApp
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded-md bg-blue-50 px-2 py-0.5 font-semibold text-blue-700">
                            <Mail className="h-3 w-3" />
                            Email
                          </span>
                        )}
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium uppercase text-slate-500">
                          {m.direction}
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-3">
                      {m.lead_id ? (
                        <Link
                          to={`/lead-details/${m.lead_id}`}
                          className="font-semibold text-propnexa-700 hover:underline"
                        >
                          {m.lead_name || `Lead #${m.lead_id}`}
                        </Link>
                      ) : (
                        <span className="font-medium text-slate-700">Unlinked Contact</span>
                      )}
                      <div className="text-[11px] text-slate-500">
                        {m.direction === 'inbound' ? m.sender_address : m.recipient_address}
                      </div>
                    </td>
                    <td className="px-4 py-3 max-w-md">
                      {m.subject && (
                        <p className="font-semibold text-slate-900 truncate">{m.subject}</p>
                      )}
                      {m.template_name && (
                        <span className="inline-flex items-center gap-1 text-[10px] font-medium text-propnexa-700">
                          <Sparkles className="h-2.5 w-2.5" />
                          Template: {m.template_name}
                        </span>
                      )}
                      <p className="text-slate-600 line-clamp-2">{m.body}</p>
                      {m.error_message && (
                        <p className="mt-1 text-[11px] font-medium text-rose-600">
                          {m.error_message}
                        </p>
                      )}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span
                        className={`inline-flex rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                          STATUS_BADGES[m.status] || 'bg-slate-100 text-slate-700 border-slate-200'
                        }`}
                      >
                        {m.status.replace(/_/g, ' ')}
                      </span>
                      {m.retry_count > 0 && (
                        <div className="mt-0.5 text-[10px] text-slate-400">
                          Retries: {m.retry_count}
                        </div>
                      )}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-[11px] text-slate-500">
                      {new Date(m.created_at).toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      {(m.status === 'failed' || m.status === 'pending_review') && (
                        <button
                          type="button"
                          disabled={retryingId === m.id}
                          onClick={() => void handleRetryOrApprove(m)}
                          className="inline-flex items-center gap-1 rounded-lg border border-propnexa-200 bg-propnexa-50 px-2.5 py-1 text-[11px] font-semibold text-propnexa-700 hover:bg-propnexa-100 disabled:opacity-50"
                        >
                          {retryingId === m.id ? (
                            <Loader2 className="h-3 w-3 animate-spin" />
                          ) : (
                            <RotateCcw className="h-3 w-3" />
                          )}
                          {m.status === 'pending_review' ? 'Approve & Send' : 'Retry'}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {/* Compose Message Modal */}
      {composeOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
          <div
            className="fixed inset-0 bg-slate-900/60 backdrop-blur-xs"
            onClick={() => setComposeOpen(false)}
          />
          <div className="relative z-10 w-full max-w-lg rounded-2xl border border-slate-200 bg-white p-6 shadow-2xl">
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h3 className="text-base font-bold text-slate-900">Send Buyer Communication</h3>
              <button
                type="button"
                onClick={() => setComposeOpen(false)}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSendSubmit} className="mt-4 space-y-4">
              {composeError && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs font-medium text-rose-800">
                  {composeError}
                </div>
              )}

              <div className="grid grid-cols-2 gap-2 rounded-xl bg-slate-100 p-1">
                <button
                  type="button"
                  onClick={() => handleChannelSwitch('whatsapp')}
                  className={`flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition ${
                    composeChannel === 'whatsapp'
                      ? 'bg-white text-emerald-700 shadow-xs'
                      : 'text-slate-600'
                  }`}
                >
                  <WhatsAppIcon className="h-3.5 w-3.5" />
                  WhatsApp
                </button>
                <button
                  type="button"
                  onClick={() => handleChannelSwitch('email')}
                  className={`flex items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold transition ${
                    composeChannel === 'email'
                      ? 'bg-white text-blue-700 shadow-xs'
                      : 'text-slate-600'
                  }`}
                >
                  <Mail className="h-3.5 w-3.5" />
                  Email
                </button>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">Buyer Lead</label>
                <select
                  value={selectedLeadId}
                  onChange={(e) => handleLeadPick(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                >
                  <option value="">-- Optional: Select CRM Lead --</option>
                  {leads.map((l) => (
                    <option key={l.id} value={l.id}>
                      {l.full_name || l.name} ({composeChannel === 'whatsapp' ? l.phone_number || l.phone || 'No phone' : l.email || 'No email'})
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  {composeChannel === 'whatsapp' ? 'WhatsApp Number (E.164)' : 'Recipient Email'}
                </label>
                <input
                  type={composeChannel === 'email' ? 'email' : 'text'}
                  required
                  value={recipientAddress}
                  onChange={(e) => setRecipientAddress(e.target.value)}
                  placeholder={composeChannel === 'whatsapp' ? '+919845012345' : 'buyer@example.com'}
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs focus:border-propnexa-500 focus:outline-hidden"
                />
              </div>

              {composeChannel === 'whatsapp' && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700">Message Mode</label>
                  <select
                    value={waMessageType}
                    onChange={(e) => setWaMessageType(e.target.value as 'template' | 'text')}
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                  >
                    <option value="template">Approved Template (Always Allowed)</option>
                    <option value="text">Free-form Text (Requires 24h Inbound Window)</option>
                  </select>
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-700">
                  Template (Optional)
                </label>
                <select
                  value={selectedTemplateId}
                  onChange={(e) => handleTemplateSelect(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                >
                  <option value="">-- Custom / Select Template --</option>
                  {channelTemplates.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </select>
              </div>

              {composeChannel === 'email' && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700">Subject</label>
                  <input
                    type="text"
                    required
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    placeholder="Property Recommendations & Site Visit"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                  />
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-700">Message Body</label>
                <textarea
                  rows={4}
                  required={composeChannel === 'email' || waMessageType === 'text'}
                  value={body}
                  onChange={(e) => setBody(e.target.value)}
                  placeholder="Write your personalized buyer message..."
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-2 text-xs"
                />
              </div>

              <div className="flex items-center justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setComposeOpen(false)}
                  className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={sending}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 disabled:opacity-50"
                >
                  {sending ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Send className="h-3.5 w-3.5" />
                  )}
                  Send Now
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
};
