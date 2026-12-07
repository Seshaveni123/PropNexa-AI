import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  Calendar,
  CheckCircle2,
  Copy,
  KeyRound,
  Loader2,
  Mail,
  Play,
  Plus,
  RefreshCw,
  Shield,
  Sliders,
  Unplug,
  Zap,
} from 'lucide-react';
import { Card } from '../components/Card';
import { PageHeader } from '../components/PageHeader';
import { WhatsAppIcon } from '../components/WhatsAppIcon';
import { useAuth } from '../contexts/AuthContext';
import { apiClient, API_BASE_URL } from '../services/api';
import type {
  AutomationExecutionLogItem,
  AutomationRuleItem,
  BackgroundJobItem,
  CalendarSyncStatusResponse,
  CommunicationTemplateItem,
  IntegrationConnectionItem,
} from '../types';

export const IntegrationsPage: React.FC = () => {
  const { user } = useAuth();
  const [searchParams] = useSearchParams();
  const isAdminOrManager = user?.role === 'admin' || user?.role === 'sales_manager';

  const [integrations, setIntegrations] = useState<IntegrationConnectionItem[]>([]);
  const [calStatus, setCalStatus] = useState<CalendarSyncStatusResponse | null>(null);
  const [rules, setRules] = useState<AutomationRuleItem[]>([]);
  const [history, setHistory] = useState<AutomationExecutionLogItem[]>([]);
  const [templates, setTemplates] = useState<CommunicationTemplateItem[]>([]);
  const [jobs, setJobs] = useState<BackgroundJobItem[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [banner, setBanner] = useState<{ type: 'success' | 'error'; text: string } | null>(null);
  const [activeTab, setActiveTab] = useState<'providers' | 'automation' | 'templates' | 'audit'>(
    'providers'
  );

  // WhatsApp Form
  const [waPhoneNumberId, setWaPhoneNumberId] = useState('');
  const [waWabaId, setWaWabaId] = useState('');
  const [waBusinessPhone, setWaBusinessPhone] = useState('');
  const [waAccessToken, setWaAccessToken] = useState('');
  const [waAppSecret, setWaAppSecret] = useState('');
  const [waVerifyToken, setWaVerifyToken] = useState('propnexa-verify-token');
  const [savingWa, setSavingWa] = useState(false);

  // Email Form
  const [emailProviderType, setEmailProviderType] = useState<'smtp' | 'sendgrid' | 'resend'>('smtp');
  const [senderEmail, setSenderEmail] = useState('');
  const [senderName, setSenderName] = useState('PropNexa Real Estate');
  const [smtpHost, setSmtpHost] = useState('smtp.gmail.com');
  const [smtpPort, setSmtpPort] = useState(587);
  const [smtpUsername, setSmtpUsername] = useState('');
  const [smtpPassword, setSmtpPassword] = useState('');
  const [smtpUseTls, setSmtpUseTls] = useState(true);
  const [emailApiKey, setEmailApiKey] = useState('');
  const [testEmailRecipient, setTestEmailRecipient] = useState('');
  const [savingEmail, setSavingEmail] = useState(false);

  // Google Calendar OAuth optional client setup
  const [gcalClientId, setGcalClientId] = useState('');
  const [gcalClientSecret, setGcalClientSecret] = useState('');
  const [gcalCalendarId, setGcalCalendarId] = useState('primary');
  const [connectingGcal, setConnectingGcal] = useState(false);
  const [syncingCal, setSyncingCal] = useState(false);

  // New Template Form
  const [tplName, setTplName] = useState('');
  const [tplChannel, setTplChannel] = useState<'whatsapp' | 'email'>('whatsapp');
  const [tplCategory, setTplCategory] = useState('general');
  const [tplSubject, setTplSubject] = useState('');
  const [tplBody, setTplBody] = useState('');
  const [tplProviderName, setTplProviderName] = useState('');
  const [savingTpl, setSavingTpl] = useState(false);

  const [testingProvider, setTestingProvider] = useState<string | null>(null);
  const [runningChecks, setRunningChecks] = useState(false);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [intList, calStat, ruleList, histList, tplList] = await Promise.all([
        apiClient.getIntegrations(),
        apiClient.getCalendarSyncStatus(),
        apiClient.getAutomationRules(),
        apiClient.getAutomationHistory(),
        apiClient.getCommunicationTemplates(),
      ]);
      setIntegrations(intList);
      setCalStatus(calStat);
      setRules(ruleList);
      setHistory(histList);
      setTemplates(tplList);

      const wa = intList.find((i: IntegrationConnectionItem) => i.provider === 'whatsapp');
      if (wa?.config) {
        if (wa.config.phone_number_id) setWaPhoneNumberId(wa.config.phone_number_id);
        if (wa.config.waba_id) setWaWabaId(wa.config.waba_id);
        if (wa.config.business_phone) setWaBusinessPhone(wa.config.business_phone);
        if (wa.config.verify_token) setWaVerifyToken(wa.config.verify_token);
      }

      const em = intList.find((i: IntegrationConnectionItem) => i.provider === 'email');
      if (em?.config) {
        if (em.config.provider_type) setEmailProviderType(em.config.provider_type);
        if (em.config.sender_email) setSenderEmail(em.config.sender_email);
        if (em.config.sender_name) setSenderName(em.config.sender_name);
        if (em.config.smtp_host) setSmtpHost(em.config.smtp_host);
        if (em.config.smtp_port) setSmtpPort(Number(em.config.smtp_port) || 587);
        if (em.config.smtp_username) setSmtpUsername(em.config.smtp_username);
        if (typeof em.config.use_tls === 'boolean') setSmtpUseTls(em.config.use_tls);
      }

      if (isAdminOrManager) {
        try {
          const jobList = await apiClient.getAutomationJobs();
          setJobs(jobList);
        } catch {
          setJobs([]);
        }
      }
    } catch (err) {
      setBanner({
        type: 'error',
        text: err instanceof Error ? err.message : 'Unable to load integration settings.',
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (searchParams.get('google_calendar') === 'connected') {
      setBanner({ type: 'success', text: 'Google Calendar connected via OAuth 2.0!' });
    }
    void loadAll();
  }, []);

  const waConn = integrations.find((i) => i.provider === 'whatsapp');
  const emailConn = integrations.find((i) => i.provider === 'email');
  const gcalConn = integrations.find((i) => i.provider === 'google_calendar');

  const webhookCallbackUrl = `${window.location.origin}/api/webhooks/whatsapp`;
  const backendApiOrigin = API_BASE_URL.replace(/\/api$/, '') || window.location.origin;

  const handleSaveWhatsApp = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingWa(true);
    setBanner(null);
    try {
      await apiClient.connectWhatsApp({
        phone_number_id: waPhoneNumberId.trim(),
        waba_id: waWabaId.trim() || undefined,
        business_phone: waBusinessPhone.trim(),
        access_token: waAccessToken.trim() || undefined,
        app_secret: waAppSecret.trim() || undefined,
        verify_token: waVerifyToken.trim() || undefined,
      });
      setWaAccessToken('');
      setWaAppSecret('');
      setBanner({ type: 'success', text: 'WhatsApp Business configuration encrypted and saved.' });
      await loadAll();
    } catch (err) {
      setBanner({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to save WhatsApp configuration.',
      });
    } finally {
      setSavingWa(false);
    }
  };

  const handleSaveEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    setBanner(null);

    if (!senderEmail.trim()) {
      setBanner({ type: 'error', text: 'Sender email address is required.' });
      return;
    }
    if (emailProviderType === 'smtp') {
      if (!smtpHost.trim()) {
        setBanner({ type: 'error', text: 'SMTP host is required (e.g. smtp.gmail.com).' });
        return;
      }
      if (!smtpPassword.trim() && !emailConn?.has_credentials) {
        setBanner({ type: 'error', text: 'SMTP password / app password is required.' });
        return;
      }
    } else if (!emailApiKey.trim() && !emailConn?.has_credentials) {
      setBanner({
        type: 'error',
        text: `${emailProviderType === 'sendgrid' ? 'SendGrid' : 'Resend'} API key is required.`,
      });
      return;
    }

    setSavingEmail(true);
    try {
      const saved = await apiClient.configureEmail(
        {
          provider_type: emailProviderType,
          sender_email: senderEmail.trim(),
          sender_name: senderName.trim() || 'PropNexa Real Estate',
          smtp_host: emailProviderType === 'smtp' ? smtpHost.trim() : undefined,
          smtp_port: emailProviderType === 'smtp' ? smtpPort : 587,
          smtp_username:
            emailProviderType === 'smtp'
              ? smtpUsername.trim() || senderEmail.trim()
              : undefined,
          smtp_password: smtpPassword.trim() || undefined,
          api_key: emailApiKey.trim() || undefined,
          use_tls: smtpUseTls,
        },
        true
      );
      setSmtpPassword('');
      setEmailApiKey('');
      if (saved?.status === 'connected' && saved?.last_tested_at) {
        setBanner({
          type: 'success',
          text: `Email provider verified and connected (${saved.display_label || senderEmail.trim()}).`,
        });
      } else {
        setBanner({
          type: 'error',
          text:
            saved?.last_error ||
            'Email configuration saved, but provider verification failed. Please check credentials.',
        });
      }
      await loadAll();
    } catch (err) {
      setBanner({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to configure email delivery.',
      });
    } finally {
      setSavingEmail(false);
    }
  };

  const handleConnectGoogleCalendar = async () => {
    setConnectingGcal(true);
    setBanner(null);
    try {
      const resp = await apiClient.getGoogleCalendarConnectUrl(
        gcalClientId.trim() || gcalClientSecret.trim()
          ? {
              client_id: gcalClientId.trim() || undefined,
              client_secret: gcalClientSecret.trim() || undefined,
              calendar_id: gcalCalendarId.trim() || 'primary',
            }
          : { calendar_id: gcalCalendarId.trim() || 'primary' }
      );
      if (!resp.configured || !resp.authorization_url) {
        setBanner({
          type: 'error',
          text:
            resp.detail ||
            'Google OAuth Client ID and Secret are required before starting OAuth flow.',
        });
        return;
      }
      window.location.href = resp.authorization_url;
    } catch (err) {
      setBanner({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to initiate Google Calendar OAuth.',
      });
    } finally {
      setConnectingGcal(false);
    }
  };

  const handleTest = async (provider: 'whatsapp' | 'email' | 'google_calendar') => {
    setTestingProvider(provider);
    setBanner(null);
    try {
      const res = await apiClient.testIntegration(
        provider,
        provider === 'email' ? testEmailRecipient.trim() || undefined : undefined
      );
      setBanner({
        type: res.success ? 'success' : 'error',
        text: `${provider.replace('_', ' ').toUpperCase()}: ${res.detail}`,
      });
      await loadAll();
    } catch (err) {
      setBanner({
        type: 'error',
        text: err instanceof Error ? err.message : 'Connection test failed.',
      });
    } finally {
      setTestingProvider(null);
    }
  };

  const handleDisconnect = async (provider: 'whatsapp' | 'email' | 'google_calendar') => {
    setBanner(null);
    try {
      await apiClient.disconnectIntegration(provider);
      setBanner({
        type: 'success',
        text: `Disconnected ${provider.replace('_', ' ')} integration.`,
      });
      await loadAll();
    } catch (err) {
      setBanner({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to disconnect integration.',
      });
    }
  };

  const handleSyncCalendar = async () => {
    setSyncingCal(true);
    setBanner(null);
    try {
      const res = await apiClient.syncGoogleCalendar();
      setBanner({
        type: res.failed_count > 0 ? 'error' : 'success',
        text: res.detail || `Synced ${res.synced_count} appointments.`,
      });
      await loadAll();
    } catch (err) {
      setBanner({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to synchronize calendar.',
      });
    } finally {
      setSyncingCal(false);
    }
  };

  const handleToggleRule = async (rule: AutomationRuleItem) => {
    try {
      const updated = await apiClient.toggleAutomationRule(rule.id, !rule.is_enabled);
      setRules((prev) => prev.map((r) => (r.id === rule.id ? updated : r)));
      setBanner({
        type: 'success',
        text: `Rule "${updated.name}" ${updated.is_enabled ? 'enabled' : 'paused'}.`,
      });
    } catch (err) {
      setBanner({
        type: 'error',
        text: err instanceof Error ? err.message : 'Unable to update automation rule.',
      });
    }
  };

  const handleToggleRepReview = async (rule: AutomationRuleItem) => {
    try {
      const updated = await apiClient.updateAutomationRule(rule.id, {
        require_rep_review: !rule.require_rep_review,
      });
      setRules((prev) => prev.map((r) => (r.id === rule.id ? updated : r)));
    } catch (err) {
      setBanner({
        type: 'error',
        text: err instanceof Error ? err.message : 'Unable to update review mode.',
      });
    }
  };

  const handleRunChecks = async () => {
    setRunningChecks(true);
    setBanner(null);
    try {
      const res = await apiClient.runAutomationChecks();
      setBanner({
        type: 'success',
        text: `Checks complete: ${res.overdue_checked || 0} overdue scanned, ${res.completed || 0} retry jobs processed.`,
      });
      await loadAll();
    } catch (err) {
      setBanner({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to run automation checks.',
      });
    } finally {
      setRunningChecks(false);
    }
  };

  const handleCreateTemplate = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingTpl(true);
    setBanner(null);
    try {
      await apiClient.createCommunicationTemplate({
        name: tplName.trim(),
        channel: tplChannel,
        category: tplCategory,
        subject: tplChannel === 'email' ? tplSubject.trim() || undefined : undefined,
        body: tplBody.trim(),
        provider_template_name:
          tplChannel === 'whatsapp' ? tplProviderName.trim() || undefined : undefined,
      });
      setTplName('');
      setTplSubject('');
      setTplBody('');
      setTplProviderName('');
      setBanner({ type: 'success', text: 'Communication template created.' });
      await loadAll();
    } catch (err) {
      setBanner({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to create template.',
      });
    } finally {
      setSavingTpl(false);
    }
  };

  const statusBadge = (st?: string) => {
    if (st === 'connected') return 'bg-emerald-50 text-emerald-700 border-emerald-200';
    if (st === 'error') return 'bg-rose-50 text-rose-700 border-rose-200';
    if (st === 'unverified') return 'bg-amber-50 text-amber-800 border-amber-200';
    return 'bg-slate-100 text-slate-600 border-slate-200';
  };

  const getEmailBadgeMeta = () => {
    if (
      !emailConn ||
      !emailConn.has_credentials ||
      emailConn.status === 'not_connected' ||
      emailConn.status === 'disconnected'
    ) {
      return { key: 'not_connected', label: 'Not Connected' };
    }
    if (emailConn.status === 'error') {
      return { key: 'error', label: 'Verification Failed' };
    }
    if (emailConn.status === 'connected' && !emailConn.last_tested_at) {
      return { key: 'unverified', label: 'Needs Verification' };
    }
    return { key: 'connected', label: 'Connected' };
  };
  const emailBadgeMeta = getEmailBadgeMeta();

  return (
    <div className="space-y-6">
      <PageHeader
        title="External Integrations & Automation"
        description="Configure Meta WhatsApp Business Cloud API, Email delivery adapters, Google Calendar OAuth sync, and communication workflows."
        actions={
          <button
            type="button"
            onClick={() => void loadAll()}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 shadow-xs"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            Refresh Status
          </button>
        }
      />

      {banner && (
        <div
          className={`flex items-center justify-between rounded-xl border px-4 py-3 text-xs font-medium ${
            banner.type === 'success'
              ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
              : 'border-rose-200 bg-rose-50 text-rose-800'
          }`}
        >
          <div className="flex items-center gap-2">
            {banner.type === 'success' ? (
              <CheckCircle2 className="h-4 w-4 shrink-0" />
            ) : (
              <AlertCircle className="h-4 w-4 shrink-0" />
            )}
            <span>{banner.text}</span>
          </div>
          <button type="button" onClick={() => setBanner(null)} className="font-bold">
            Dismiss
          </button>
        </div>
      )}

      {/* Navigation Tabs */}
      <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 pb-3">
        {[
          { id: 'providers', label: 'Channel Providers (3)', icon: Sliders },
          { id: 'automation', label: `Automation Workflows (${rules.length})`, icon: Zap },
          { id: 'templates', label: `Message Templates (${templates.length})`, icon: WhatsAppIcon },
          { id: 'audit', label: `Execution Audit & Jobs (${history.length})`, icon: Shield },
        ].map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              type="button"
              onClick={() => setActiveTab(tab.id as any)}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
                activeTab === tab.id
                  ? 'bg-propnexa-600 text-white shadow-xs'
                  : 'bg-white text-slate-600 border border-slate-200 hover:bg-slate-50'
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {tab.label}
            </button>
          );
        })}
      </div>

      {loading ? (
        <Card className="flex h-64 items-center justify-center">
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <Loader2 className="h-5 w-5 animate-spin text-propnexa-600" />
            <span>Loading encrypted provider configuration...</span>
          </div>
        </Card>
      ) : activeTab === 'providers' ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* 1. WhatsApp Business Cloud API */}
          <Card className="p-5 space-y-4">
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700 shrink-0">
                  <WhatsAppIcon className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900">WhatsApp Cloud API</h3>
                  <p className="text-[11px] text-slate-500">Official Meta Graph API</p>
                </div>
              </div>
              <span
                className={`rounded-full border px-2.5 py-0.5 text-[10px] font-bold uppercase ${statusBadge(
                  waConn?.status
                )}`}
              >
                {waConn?.status?.replace('_', ' ') || 'not connected'}
              </span>
            </div>

            {waConn?.masked_credential_preview && (
              <div className="flex items-center gap-1.5 rounded-lg bg-slate-50 px-2.5 py-1.5 text-[11px] text-slate-600">
                <KeyRound className="h-3.5 w-3.5 text-slate-400" />
                <span>Token: {waConn.masked_credential_preview}</span>
              </div>
            )}

            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-[11px] space-y-1">
              <p className="font-semibold text-slate-700">Webhook Endpoint</p>
              <div className="flex items-center justify-between gap-2">
                <code className="truncate text-[10px] text-slate-600">
                  {backendApiOrigin.startsWith('http')
                    ? `${backendApiOrigin}/api/webhooks/whatsapp`
                    : webhookCallbackUrl}
                </code>
                <button
                  type="button"
                  onClick={() => void navigator.clipboard?.writeText(webhookCallbackUrl)}
                  className="text-propnexa-600 hover:text-propnexa-800 shrink-0"
                  title="Copy Webhook URL"
                >
                  <Copy className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>

            <form onSubmit={handleSaveWhatsApp} className="space-y-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-700">
                  Phone Number ID *
                </label>
                <input
                  type="text"
                  required
                  disabled={!isAdminOrManager}
                  value={waPhoneNumberId}
                  onChange={(e) => setWaPhoneNumberId(e.target.value)}
                  placeholder="e.g. 109876543210123"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs disabled:bg-slate-50"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-700">
                    Business Phone *
                  </label>
                  <input
                    type="text"
                    required
                    disabled={!isAdminOrManager}
                    value={waBusinessPhone}
                    onChange={(e) => setWaBusinessPhone(e.target.value)}
                    placeholder="+919800012345"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs disabled:bg-slate-50"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-700">WABA ID</label>
                  <input
                    type="text"
                    disabled={!isAdminOrManager}
                    value={waWabaId}
                    onChange={(e) => setWaWabaId(e.target.value)}
                    placeholder="Optional"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs disabled:bg-slate-50"
                  />
                </div>
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-700">
                  Permanent Access Token {waConn?.has_credentials ? '(leave blank to keep)' : '*'}
                </label>
                <input
                  type="password"
                  disabled={!isAdminOrManager}
                  value={waAccessToken}
                  onChange={(e) => setWaAccessToken(e.target.value)}
                  placeholder="EAAG..."
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs disabled:bg-slate-50"
                />
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-700">App Secret</label>
                  <input
                    type="password"
                    disabled={!isAdminOrManager}
                    value={waAppSecret}
                    onChange={(e) => setWaAppSecret(e.target.value)}
                    placeholder="HMAC webhook key"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs disabled:bg-slate-50"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-700">
                    Verify Token
                  </label>
                  <input
                    type="text"
                    disabled={!isAdminOrManager}
                    value={waVerifyToken}
                    onChange={(e) => setWaVerifyToken(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs disabled:bg-slate-50"
                  />
                </div>
              </div>

              {isAdminOrManager ? (
                <div className="flex flex-wrap items-center gap-2 pt-2">
                  <button
                    type="submit"
                    disabled={savingWa}
                    className="rounded-xl bg-propnexa-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 disabled:opacity-50"
                  >
                    {savingWa ? 'Saving...' : 'Save & Connect'}
                  </button>
                  <button
                    type="button"
                    disabled={testingProvider === 'whatsapp'}
                    onClick={() => void handleTest('whatsapp')}
                    className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    {testingProvider === 'whatsapp' ? 'Testing...' : 'Test'}
                  </button>
                  {waConn?.status === 'connected' && (
                    <button
                      type="button"
                      onClick={() => void handleDisconnect('whatsapp')}
                      className="ml-auto inline-flex items-center gap-1 rounded-xl px-2.5 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-50"
                    >
                      <Unplug className="h-3.5 w-3.5" />
                      Disconnect
                    </button>
                  )}
                </div>
              ) : (
                <p className="text-[11px] text-slate-400">
                  Admin or Sales Manager access required to modify agency WhatsApp credentials.
                </p>
              )}
            </form>
          </Card>

          {/* 2. Email Provider */}
          <Card className="p-5 space-y-4">
            <div className="flex items-start justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-50 text-blue-700 shrink-0">
                  <Mail className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900">Email Delivery</h3>
                  <p className="text-[11px] text-slate-500">SMTP, SendGrid, or Resend</p>
                </div>
              </div>
              <span
                className={`rounded-full border px-2.5 py-0.5 text-[10px] font-bold uppercase shrink-0 ${statusBadge(
                  emailBadgeMeta.key
                )}`}
              >
                {emailBadgeMeta.label}
              </span>
            </div>

            {emailConn?.masked_credential_preview && emailBadgeMeta.key !== 'not_connected' && (
              <div className="flex items-center justify-between gap-1.5 rounded-lg bg-slate-50 px-2.5 py-1.5 text-[11px] text-slate-600">
                <span className="inline-flex items-center gap-1.5">
                  <KeyRound className="h-3.5 w-3.5 text-slate-400 shrink-0" />
                  <span>Secret: {emailConn.masked_credential_preview}</span>
                </span>
                {emailConn.last_tested_at && (
                  <span className="text-[10px] text-emerald-700 font-medium">
                    Verified
                  </span>
                )}
              </div>
            )}

            {emailBadgeMeta.key === 'not_connected' && (
              <div className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-[11px] text-slate-600">
                Email delivery is currently <span className="font-semibold">Not Connected</span>. Configure SMTP, SendGrid, or Resend credentials and verify connection before sending emails.
              </div>
            )}

            {emailConn?.last_error && (
              <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-[11px] font-medium text-rose-800">
                {emailConn.last_error}
              </div>
            )}

            <form onSubmit={handleSaveEmail} className="space-y-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-700">
                  Provider Adapter
                </label>
                <select
                  disabled={!isAdminOrManager}
                  value={emailProviderType}
                  onChange={(e) => setEmailProviderType(e.target.value as any)}
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs disabled:bg-slate-50"
                >
                  <option value="smtp">SMTP Server</option>
                  <option value="sendgrid">SendGrid API</option>
                  <option value="resend">Resend API</option>
                </select>
              </div>
              <div className="grid grid-cols-2 gap-2">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-700">
                    Sender Email *
                  </label>
                  <input
                    type="email"
                    required
                    disabled={!isAdminOrManager}
                    value={senderEmail}
                    onChange={(e) => setSenderEmail(e.target.value)}
                    placeholder="advisory@agency.com"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs disabled:bg-slate-50"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-semibold text-slate-700">
                    Sender Name
                  </label>
                  <input
                    type="text"
                    disabled={!isAdminOrManager}
                    value={senderName}
                    onChange={(e) => setSenderName(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs disabled:bg-slate-50"
                  />
                </div>
              </div>

              {emailProviderType === 'smtp' ? (
                <>
                  <div className="grid grid-cols-3 gap-2">
                    <div className="col-span-2">
                      <label className="block text-[11px] font-semibold text-slate-700">
                        SMTP Host
                      </label>
                      <input
                        type="text"
                        disabled={!isAdminOrManager}
                        value={smtpHost}
                        onChange={(e) => setSmtpHost(e.target.value)}
                        className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold text-slate-700">Port</label>
                      <input
                        type="number"
                        disabled={!isAdminOrManager}
                        value={smtpPort}
                        onChange={(e) => setSmtpPort(Number(e.target.value) || 587)}
                        className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                      />
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label className="block text-[11px] font-semibold text-slate-700">
                        SMTP Username
                      </label>
                      <input
                        type="text"
                        disabled={!isAdminOrManager}
                        value={smtpUsername}
                        onChange={(e) => setSmtpUsername(e.target.value)}
                        className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] font-semibold text-slate-700">
                        SMTP Password {emailConn?.has_credentials ? '(saved)' : '*'}
                      </label>
                      <input
                        type="password"
                        disabled={!isAdminOrManager}
                        value={smtpPassword}
                        onChange={(e) => setSmtpPassword(e.target.value)}
                        placeholder={emailConn?.has_credentials ? 'Leave blank to keep' : 'App password'}
                        className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                      />
                    </div>
                  </div>
                  <label className="inline-flex items-center gap-2 text-[11px] font-medium text-slate-700 cursor-pointer">
                    <input
                      type="checkbox"
                      disabled={!isAdminOrManager}
                      checked={smtpUseTls}
                      onChange={(e) => setSmtpUseTls(e.target.checked)}
                    />
                    Use STARTTLS / TLS encryption
                  </label>
                </>
              ) : (
                <div>
                  <label className="block text-[11px] font-semibold text-slate-700">
                    {emailProviderType === 'sendgrid' ? 'SendGrid' : 'Resend'} API Key{' '}
                    {emailConn?.has_credentials ? '(saved)' : '*'}
                  </label>
                  <input
                    type="password"
                    disabled={!isAdminOrManager}
                    value={emailApiKey}
                    onChange={(e) => setEmailApiKey(e.target.value)}
                    placeholder={
                      emailConn?.has_credentials ? 'Leave blank to keep saved key' : 'SG.xxx / re_xxx'
                    }
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                  />
                </div>
              )}

              <div>
                <label className="block text-[11px] font-semibold text-slate-700">
                  Optional Test Recipient Email
                </label>
                <input
                  type="email"
                  value={testEmailRecipient}
                  onChange={(e) => setTestEmailRecipient(e.target.value)}
                  placeholder="Send live test email on Test Connection"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                />
              </div>

              {isAdminOrManager ? (
                <div className="flex flex-wrap items-center gap-2 pt-2">
                  <button
                    type="submit"
                    disabled={savingEmail}
                    className="rounded-xl bg-propnexa-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 disabled:opacity-50"
                  >
                    {savingEmail ? 'Verifying...' : 'Save & Verify'}
                  </button>
                  <button
                    type="button"
                    disabled={testingProvider === 'email'}
                    onClick={() => void handleTest('email')}
                    className="rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                  >
                    {testingProvider === 'email' ? 'Testing...' : 'Test Connection'}
                  </button>
                  {(emailConn?.has_credentials ||
                    emailConn?.status === 'connected' ||
                    emailConn?.status === 'error') && (
                    <button
                      type="button"
                      onClick={() => void handleDisconnect('email')}
                      className="ml-auto inline-flex items-center gap-1 rounded-xl px-2.5 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-50"
                    >
                      <Unplug className="h-3.5 w-3.5" />
                      Disconnect
                    </button>
                  )}
                </div>
              ) : (
                <p className="text-[11px] text-slate-400">
                  Admin or Sales Manager access required to configure agency email delivery.
                </p>
              )}
            </form>
          </Card>

          {/* 3. Google Calendar OAuth 2.0 */}
          <Card className="p-5 space-y-4">
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-2.5">
                <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-50 text-amber-700">
                  <Calendar className="h-5 w-5" />
                </div>
                <div>
                  <h3 className="text-sm font-bold text-slate-900">Google Calendar</h3>
                  <p className="text-[11px] text-slate-500">OAuth 2.0 Appointment Sync</p>
                </div>
              </div>
              <span
                className={`rounded-full border px-2.5 py-0.5 text-[10px] font-bold uppercase ${statusBadge(
                  gcalConn?.status
                )}`}
              >
                {calStatus?.connected ? 'connected' : gcalConn?.status || 'not connected'}
              </span>
            </div>

            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="text-slate-500">Account:</span>
                <span className="font-semibold text-slate-800">
                  {calStatus?.account_email || 'Not linked'}
                </span>
              </div>
              <div className="flex items-center justify-between">
                <span className="text-slate-500">Synced Events:</span>
                <span className="font-semibold text-emerald-700">
                  {calStatus?.synced_appointments_count ?? 0}
                </span>
              </div>
              {(calStatus?.failed_sync_count ?? 0) > 0 && (
                <div className="flex items-center justify-between">
                  <span className="text-slate-500">Sync Errors:</span>
                  <span className="font-semibold text-rose-600">{calStatus?.failed_sync_count}</span>
                </div>
              )}
            </div>

            <div className="space-y-2.5">
              <div>
                <label className="block text-[11px] font-semibold text-slate-700">
                  Target Calendar ID
                </label>
                <input
                  type="text"
                  value={gcalCalendarId}
                  onChange={(e) => setGcalCalendarId(e.target.value)}
                  placeholder="primary"
                  className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                />
              </div>

              {isAdminOrManager && (
                <div className="space-y-2 rounded-xl border border-dashed border-slate-200 p-3">
                  <p className="text-[11px] font-semibold text-slate-600">
                    Optional OAuth App Override (if not in backend .env)
                  </p>
                  <input
                    type="text"
                    value={gcalClientId}
                    onChange={(e) => setGcalClientId(e.target.value)}
                    placeholder="Google Client ID"
                    className="w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                  />
                  <input
                    type="password"
                    value={gcalClientSecret}
                    onChange={(e) => setGcalClientSecret(e.target.value)}
                    placeholder="Google Client Secret"
                    className="w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                  />
                </div>
              )}

              <div className="flex flex-wrap items-center gap-2 pt-2">
                <button
                  type="button"
                  disabled={connectingGcal}
                  onClick={() => void handleConnectGoogleCalendar()}
                  className="rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                >
                  {connectingGcal
                    ? 'Redirecting...'
                    : calStatus?.connected
                    ? 'Reconnect Google'
                    : 'Connect Google Calendar'}
                </button>
                {calStatus?.connected && (
                  <>
                    <button
                      type="button"
                      disabled={syncingCal}
                      onClick={() => void handleSyncCalendar()}
                      className="rounded-xl border border-propnexa-200 bg-propnexa-50 px-3 py-2 text-xs font-semibold text-propnexa-700 hover:bg-propnexa-100"
                    >
                      {syncingCal ? 'Syncing...' : 'Sync Now'}
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDisconnect('google_calendar')}
                      className="ml-auto inline-flex items-center gap-1 rounded-xl px-2.5 py-2 text-xs font-semibold text-rose-600 hover:bg-rose-50"
                    >
                      <Unplug className="h-3.5 w-3.5" />
                      Disconnect
                    </button>
                  </>
                )}
              </div>
              <p className="text-[11px] text-slate-400">
                PropNexa internal scheduling always works cleanly even when Google Calendar is disconnected.
              </p>
            </div>
          </Card>
        </div>
      ) : activeTab === 'automation' ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-200 bg-white p-4">
            <div>
              <h3 className="text-sm font-bold text-slate-900">Automated Communication Rules</h3>
              <p className="text-xs text-slate-500">
                Respects buyer opt-out & channel consent automatically. Toggle rep-review mode to require manual approval before dispatch.
              </p>
            </div>
            {isAdminOrManager && (
              <button
                type="button"
                disabled={runningChecks}
                onClick={() => void handleRunChecks()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-propnexa-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-propnexa-700 disabled:opacity-50"
              >
                {runningChecks ? (
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                ) : (
                  <Play className="h-3.5 w-3.5" />
                )}
                Run Overdue & Retry Queue
              </button>
            )}
          </div>

          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {rules.map((rule) => (
              <Card key={rule.id} className="p-4 flex flex-col justify-between gap-3">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-bold uppercase text-slate-700">
                        {rule.channel}
                      </span>
                      <span className="rounded-md bg-propnexa-50 px-2 py-0.5 text-[10px] font-semibold text-propnexa-700">
                        {rule.trigger_event.replace(/_/g, ' ')}
                      </span>
                    </div>
                    <h4 className="mt-2 text-sm font-bold text-slate-900">{rule.name}</h4>
                    {rule.config?.description && (
                      <p className="mt-0.5 text-xs text-slate-500">{rule.config.description}</p>
                    )}
                  </div>
                  <button
                    type="button"
                    disabled={!isAdminOrManager}
                    onClick={() => void handleToggleRule(rule)}
                    className={`shrink-0 rounded-full px-3 py-1 text-[11px] font-bold transition ${
                      rule.is_enabled
                        ? 'bg-emerald-600 text-white hover:bg-emerald-700'
                        : 'bg-slate-200 text-slate-700 hover:bg-slate-300'
                    } disabled:opacity-60`}
                  >
                    {rule.is_enabled ? 'Enabled' : 'Paused'}
                  </button>
                </div>

                <div className="flex items-center justify-between border-t border-slate-100 pt-2.5 text-[11px]">
                  <span className="text-slate-500">
                    Delay: {rule.delay_minutes}m · Template ID: {rule.template_id ?? 'Default'}
                  </span>
                  {rule.channel !== 'in_app' && (
                    <button
                      type="button"
                      disabled={!isAdminOrManager}
                      onClick={() => void handleToggleRepReview(rule)}
                      className={`rounded-lg px-2 py-0.5 font-semibold ${
                        rule.require_rep_review
                          ? 'bg-amber-50 text-amber-800 border border-amber-200'
                          : 'bg-slate-100 text-slate-600'
                      }`}
                    >
                      {rule.require_rep_review ? 'Rep Review Required' : 'Auto-Dispatch'}
                    </button>
                  )}
                </div>
              </Card>
            ))}
          </div>
        </div>
      ) : activeTab === 'templates' ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {isAdminOrManager && (
            <Card className="p-5 h-fit">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
                <Plus className="h-4 w-4 text-propnexa-600" />
                Create Reusable Template
              </h3>
              <form onSubmit={handleCreateTemplate} className="mt-4 space-y-3">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-700">Name *</label>
                  <input
                    type="text"
                    required
                    value={tplName}
                    onChange={(e) => setTplName(e.target.value)}
                    placeholder="e.g. Weekend Open House Invite"
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                  />
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-700">Channel</label>
                    <select
                      value={tplChannel}
                      onChange={(e) => setTplChannel(e.target.value as any)}
                      className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                    >
                      <option value="whatsapp">WhatsApp</option>
                      <option value="email">Email</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-700">Category</label>
                    <select
                      value={tplCategory}
                      onChange={(e) => setTplCategory(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                    >
                      <option value="welcome">Welcome</option>
                      <option value="followup_reminder">Follow-up Reminder</option>
                      <option value="appointment_confirmation">Site Visit</option>
                      <option value="property_info">Property Info</option>
                      <option value="general">General</option>
                    </select>
                  </div>
                </div>
                {tplChannel === 'whatsapp' ? (
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-700">
                      Meta Approved Template Name
                    </label>
                    <input
                      type="text"
                      value={tplProviderName}
                      onChange={(e) => setTplProviderName(e.target.value)}
                      placeholder="propnexa_custom_template"
                      className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                    />
                  </div>
                ) : (
                  <div>
                    <label className="block text-[11px] font-semibold text-slate-700">
                      Email Subject
                    </label>
                    <input
                      type="text"
                      value={tplSubject}
                      onChange={(e) => setTplSubject(e.target.value)}
                      placeholder="Hello {{lead_name}}, curated homes in {{city}}"
                      className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                    />
                  </div>
                )}
                <div>
                  <label className="block text-[11px] font-semibold text-slate-700">
                    Body (supports {'{{lead_name}}'}, {'{{city}}'}, {'{{property_name}}'}) *
                  </label>
                  <textarea
                    rows={4}
                    required
                    value={tplBody}
                    onChange={(e) => setTplBody(e.target.value)}
                    className="mt-1 w-full rounded-xl border border-slate-200 px-3 py-1.5 text-xs"
                  />
                </div>
                <button
                  type="submit"
                  disabled={savingTpl}
                  className="w-full rounded-xl bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white hover:bg-propnexa-700"
                >
                  {savingTpl ? 'Saving...' : 'Save Template'}
                </button>
              </form>
            </Card>
          )}

          <div className={isAdminOrManager ? 'lg:col-span-2 space-y-3' : 'lg:col-span-3 space-y-3'}>
            {templates.map((tpl) => (
              <Card key={tpl.id} className="p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span
                      className={`inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[10px] font-bold uppercase ${
                        tpl.channel === 'whatsapp'
                          ? 'bg-emerald-50 text-emerald-700'
                          : 'bg-blue-50 text-blue-700'
                      }`}
                    >
                      {tpl.channel === 'whatsapp' ? (
                        <WhatsAppIcon className="h-3 w-3" />
                      ) : (
                        <Mail className="h-3 w-3 shrink-0" />
                      )}
                      {tpl.channel}
                    </span>
                    <h4 className="text-sm font-bold text-slate-900">{tpl.name}</h4>
                  </div>
                  <span className="text-[11px] font-medium text-slate-400">
                    {tpl.category.replace(/_/g, ' ')}
                  </span>
                </div>
                {tpl.subject && (
                  <p className="text-xs font-semibold text-slate-700">Subject: {tpl.subject}</p>
                )}
                <p className="text-xs text-slate-600 whitespace-pre-line">{tpl.body}</p>
              </Card>
            ))}
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          <Card className="overflow-hidden">
            <div className="border-b border-slate-200 px-4 py-3">
              <h3 className="text-sm font-bold text-slate-900">
                Automation Execution Audit Log
              </h3>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-[11px] font-semibold uppercase text-slate-500">
                  <tr>
                    <th className="px-4 py-2.5">Rule ID</th>
                    <th className="px-4 py-2.5">Lead</th>
                    <th className="px-4 py-2.5">Outcome</th>
                    <th className="px-4 py-2.5">Detail</th>
                    <th className="px-4 py-2.5">Timestamp</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {history.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="px-4 py-6 text-center text-slate-400">
                        No automation executions recorded yet.
                      </td>
                    </tr>
                  ) : (
                    history.map((h) => (
                      <tr key={h.id}>
                        <td className="px-4 py-2.5 font-semibold">#{h.rule_id ?? '-'}</td>
                        <td className="px-4 py-2.5">Lead #{h.lead_id ?? '-'}</td>
                        <td className="px-4 py-2.5">
                          <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
                            {h.status}
                          </span>
                        </td>
                        <td className="px-4 py-2.5 text-slate-600">{h.detail}</td>
                        <td className="px-4 py-2.5 text-slate-400">
                          {new Date(h.created_at).toLocaleString()}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </Card>

          {isAdminOrManager && jobs.length > 0 && (
            <Card className="overflow-hidden">
              <div className="border-b border-slate-200 px-4 py-3">
                <h3 className="text-sm font-bold text-slate-900">
                  Background Retry Queue ({jobs.length})
                </h3>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 text-[11px] font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-2.5">Job Type</th>
                      <th className="px-4 py-2.5">Status</th>
                      <th className="px-4 py-2.5">Attempts</th>
                      <th className="px-4 py-2.5">Last Error</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {jobs.map((j) => (
                      <tr key={j.id}>
                        <td className="px-4 py-2.5 font-semibold">{j.job_type}</td>
                        <td className="px-4 py-2.5">{j.status}</td>
                        <td className="px-4 py-2.5">
                          {j.attempts} / {j.max_attempts}
                        </td>
                        <td className="px-4 py-2.5 text-rose-600">{j.last_error || '-'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
};
