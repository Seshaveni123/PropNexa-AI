import { SESSION_EXPIRED_EVENT, TOKEN_KEY, type AuthUser, type UserRole } from '../contexts/AuthContext';
import type {
  AdminOverviewKPIs,
  AIInsightsResponse,
  AnalyticsOverview,
  Appointment,
  CallSummary,
  ChatResponse,
  ConversionAnalyticsResponse,
  ConversationMessage,
  ConversationSession,
  FollowUp,
  FollowUpCreatePayload,
  FollowUpListResponse,
  FollowUpSuggestion,
  FollowUpUpdatePayload,
  KnowledgeDocument,
  Lead,
  LeadActivity,
  LeadDetails,
  LeadIntelligenceItem,
  LeadIntelligenceListResponse,
  LeadListResponse,
  LeadPayload,
  LeadScoreHistoryItem,
  LeadSourceAnalyticsResponse,
  LeadSummary,
  NotificationItem,
  NotificationListResponse,
  PropertyDemandResponse,
  PropertyImage,
  PropertyItem,
  PropertyListResponse,
  PropertyPayload,
  PropertySummary,
  RegisteredCustomerDetail,
  RegisteredCustomerItem,
  RepPerformanceResponse,
  RepresentativeAvailability,
  RevenueForecastResponse,
  SalesFunnelResponse,
  SimilarPropertiesResponse,
  LeadPropertyMatchesResponse,
  RetrievedSource,
  SystemHealth,
  VoiceHandoffResponse,
  VoiceMessageResponse,
  VoiceSession,
} from '../types';

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api';

export class ApiError extends Error {
  status: number;

  constructor(message: string, status = 0) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  const token = sessionStorage.getItem(TOKEN_KEY);
  try {
    const response = await fetch(url, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(options?.headers || {}),
      },
    });

    if (!response.ok) {
      let detail = `Request failed with status ${response.status}`;
      try {
        const body = await response.json();
        if (body?.detail) {
          detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
        }
      } catch {
        // Ignore non-JSON error payloads
      }
      if (response.status === 401 && path !== '/health') {
        window.dispatchEvent(
          new CustomEvent(SESSION_EXPIRED_EVENT, { detail: { message: detail } })
        );
      }
      throw new ApiError(detail, response.status);
    }

    return (await response.json()) as T;
  } catch (err) {
    if (err instanceof ApiError) {
      throw err;
    }
    throw new ApiError(
      'Unable to reach the PropNexa backend. Ensure the backend service is running.',
      0
    );
  }
}

export const apiClient = {
  async getHealth(): Promise<SystemHealth> {
    try {
      const data = await request<{
        status: string;
        gemini_configured: boolean;
        database_connected: boolean;
        rag_indexed: boolean;
      }>('/health');
      return {
        status: data.status === 'ok' ? 'online' : 'degraded',
        gemini_configured: Boolean(data.gemini_configured),
        database_connected: Boolean(data.database_connected),
        rag_indexed: Boolean(data.rag_indexed),
        checked_at: new Date().toISOString(),
      };
    } catch (err) {
      return {
        status: 'offline',
        gemini_configured: false,
        database_connected: false,
        rag_indexed: false,
        checked_at: new Date().toISOString(),
        error: err instanceof Error ? err.message : 'Service unavailable',
      };
    }
  },

  sendAgentChat: (payload: {
    session_id: string;
    message: string;
    channel: 'voice' | 'text';
    request_id?: string;
  }) =>
    request<ChatResponse>('/agent/chat', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  chat: (payload: { session_id: string; message: string; channel?: 'voice' | 'text' }) =>
    request<ChatResponse>('/agent/chat', {
      method: 'POST',
      body: JSON.stringify({ ...payload, channel: payload.channel || 'text' }),
    }),

  getAnalyticsOverview: (params?: {
    start_date?: string;
    end_date?: string;
    city?: string;
    lead_source?: string;
    rep_id?: number;
  }) => {
    const sp = new URLSearchParams();
    if (params?.start_date) sp.set('start_date', params.start_date);
    if (params?.end_date) sp.set('end_date', params.end_date);
    if (params?.city && params.city !== 'all') sp.set('city', params.city);
    if (params?.lead_source && params.lead_source !== 'all') sp.set('lead_source', params.lead_source);
    if (params?.rep_id) sp.set('rep_id', String(params.rep_id));
    const qs = sp.toString();
    return request<AnalyticsOverview>(`/analytics/overview${qs ? `?${qs}` : ''}`);
  },

  getLeads: (params?: Record<string, string | number | boolean | undefined>) => {
    const q = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '') {
          q.append(k, String(v));
        }
      });
    }
    const qs = q.toString();
    return request<Lead[]>(`/leads${qs ? `?${qs}` : ''}`);
  },
  getLeadsPaginated: (params?: Record<string, string | number | boolean | undefined>) => {
    const q = new URLSearchParams();
    q.append('paginated', 'true');
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '') {
          q.append(k, String(v));
        }
      });
    }
    return request<LeadListResponse>(`/leads?${q.toString()}`);
  },
  getLeadsSummary: () => request<LeadSummary>('/leads/summary'),
  getLead: (leadId: number) => request<Lead>(`/leads/${leadId}`),
  getLeadDetails: (leadId: number) => request<LeadDetails>(`/leads/${leadId}/details`),
  createLead: (payload: LeadPayload) =>
    request<Lead>('/leads', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateLead: (
    leadId: number,
    payload: Partial<LeadPayload>
  ) =>
    request<Lead>(`/leads/${leadId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  updateLeadStatus: (leadId: number, statusVal: string, notes?: string) =>
    request<Lead>(`/leads/${leadId}/status`, {
      method: 'PATCH',
      body: JSON.stringify({ lead_status: statusVal, notes }),
    }),
  assignLead: (leadId: number, assignedRepId: number | null, notes?: string) =>
    request<Lead>(`/leads/${leadId}/assign`, {
      method: 'PATCH',
      body: JSON.stringify({ assigned_rep_id: assignedRepId, notes }),
    }),
  addLeadActivity: (
    leadId: number,
    activity: { activity_type: string; title: string; description?: string }
  ) =>
    request<LeadActivity>(`/leads/${leadId}/activities`, {
      method: 'POST',
      body: JSON.stringify(activity),
    }),
  deleteLead: (leadId: number) =>
    request<{ success: boolean; message: string }>(`/leads/${leadId}`, {
      method: 'DELETE',
    }),
  seedDemoLeads: () =>
    request<Lead[]>('/leads/demo/seed', {
      method: 'POST',
    }),

  getAppointments: (params?: {
    rep_id?: number;
    lead_id?: number;
    property_id?: number;
    status?: string;
    date_filter?: string;
    start_date?: string;
    end_date?: string;
  }) => {
    const sp = new URLSearchParams();
    if (params?.rep_id) sp.set('rep_id', String(params.rep_id));
    if (params?.lead_id) sp.set('lead_id', String(params.lead_id));
    if (params?.property_id) sp.set('property_id', String(params.property_id));
    if (params?.status) sp.set('status', params.status);
    if (params?.date_filter) sp.set('date_filter', params.date_filter);
    if (params?.start_date) sp.set('start_date', params.start_date);
    if (params?.end_date) sp.set('end_date', params.end_date);
    const qs = sp.toString();
    return request<Appointment[]>(`/appointments${qs ? `?${qs}` : ''}`);
  },
  getAppointmentDetails: (appointmentId: number) =>
    request<Appointment>(`/appointments/${appointmentId}`),
  getAvailableSlots: (date: string, repId?: number) => {
    const qs = repId ? `&rep_id=${repId}` : '';
    return request<{ date: string; available_slots: string[] }>(
      `/appointments/slots?date=${encodeURIComponent(date)}${qs}`
    );
  },
  checkRepresentativeAvailability: (repId: number, date: string) =>
    request<RepresentativeAvailability>(
      `/appointments/availability?rep_id=${repId}&date=${encodeURIComponent(date)}`
    ),
  bookAppointment: (payload: {
    lead_id: number;
    scheduled_date: string;
    scheduled_time: string;
    topic?: string;
    property_id?: number;
    assigned_rep_id?: number;
    appointment_type?: string;
    end_time?: string;
    location?: string;
    notes?: string;
    reminder_minutes_before?: number;
  }) =>
    request<Appointment>('/appointments', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateAppointment: (appointmentId: number, payload: Partial<Appointment>) =>
    request<Appointment>(`/appointments/${appointmentId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  cancelAppointment: (appointmentId: number, reason?: string) =>
    request<Appointment>(`/appointments/${appointmentId}/cancel`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),

  // Phase 7: Follow-ups & Task Workspace
  getFollowups: (params?: {
    rep_id?: number;
    lead_id?: number;
    status?: string;
    priority?: string;
    date_filter?: string;
    search?: string;
  }) => {
    const sp = new URLSearchParams();
    if (params?.rep_id) sp.set('rep_id', String(params.rep_id));
    if (params?.lead_id) sp.set('lead_id', String(params.lead_id));
    if (params?.status) sp.set('status', params.status);
    if (params?.priority) sp.set('priority', params.priority);
    if (params?.date_filter) sp.set('date_filter', params.date_filter);
    if (params?.search) sp.set('search', params.search);
    const qs = sp.toString();
    return request<FollowUpListResponse>(`/followups${qs ? `?${qs}` : ''}`);
  },
  getFollowupSuggestions: (repId?: number) => {
    const qs = repId ? `?rep_id=${repId}` : '';
    return request<FollowUpSuggestion[]>(`/followups/suggestions${qs}`);
  },
  createFollowup: (payload: FollowUpCreatePayload) =>
    request<FollowUp>('/followups', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getFollowupDetails: (id: number) =>
    request<FollowUp>(`/followups/${id}`),
  updateFollowup: (id: number, payload: FollowUpUpdatePayload) =>
    request<FollowUp>(`/followups/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  completeFollowup: (id: number, completionNotes?: string) =>
    request<FollowUp>(`/followups/${id}/complete`, {
      method: 'PATCH',
      body: JSON.stringify({ completion_notes: completionNotes }),
    }),
  rescheduleFollowup: (
    id: number,
    payload: { scheduled_date: string; scheduled_time: string; reason?: string }
  ) =>
    request<FollowUp>(`/followups/${id}/reschedule`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    }),
  deleteFollowup: (id: number) =>
    request<void>(`/followups/${id}`, {
      method: 'DELETE',
    }),

  // Phase 7: In-App Notifications & Reminders
  getNotifications: (params?: { unread_only?: boolean; limit?: number }) => {
    const sp = new URLSearchParams();
    if (params?.unread_only) sp.set('unread_only', 'true');
    if (params?.limit) sp.set('limit', String(params.limit));
    const qs = sp.toString();
    return request<NotificationListResponse>(`/notifications${qs ? `?${qs}` : ''}`);
  },
  markNotificationRead: (id: number) =>
    request<NotificationItem>(`/notifications/${id}/read`, {
      method: 'PATCH',
    }),
  markAllNotificationsRead: () =>
    request<{ marked_read: number }>('/notifications/read-all', {
      method: 'POST',
    }),
  triggerReminderCheck: () =>
    request<{ reminders_generated: number }>('/notifications/reminders/generate', {
      method: 'POST',
    }),

  getConversations: () => request<ConversationSession[]>('/conversations'),
  getConversationMessages: (sessionId: string) =>
    request<ConversationMessage[]>(
      `/conversations/${encodeURIComponent(sessionId)}/messages`
    ),

  getCallSummaries: () => request<CallSummary[]>('/summaries'),
  generateCallSummary: (sessionId: string) =>
    request<CallSummary>(`/summaries/generate/${encodeURIComponent(sessionId)}`, {
      method: 'POST',
    }),

  createVoiceSession: (payload?: { session_id?: string; lead_id?: number; metadata?: Record<string, any> }) =>
    request<VoiceSession>('/voice/sessions', {
      method: 'POST',
      body: JSON.stringify(payload || {}),
    }),
  listVoiceSessions: (channel = 'voice') =>
    request<VoiceSession[]>(`/voice/sessions?channel=${encodeURIComponent(channel)}`),
  getVoiceSession: (sessionId: string) =>
    request<VoiceSession>(`/voice/sessions/${encodeURIComponent(sessionId)}`),
  sendVoiceMessage: (
    sessionId: string,
    payload: { message: string; speaker_name?: string; request_id?: string }
  ) =>
    request<VoiceMessageResponse>(`/voice/sessions/${encodeURIComponent(sessionId)}/messages`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  completeVoiceSession: (sessionId: string, durationSeconds?: number) =>
    request<VoiceSession>(`/voice/sessions/${encodeURIComponent(sessionId)}/complete`, {
      method: 'POST',
      body: JSON.stringify(durationSeconds !== undefined ? { duration_seconds: durationSeconds } : {}),
    }),
  requestVoiceHandoff: (
    sessionId: string,
    payload: { reason: string; notes?: string; assigned_rep_id?: number }
  ) =>
    request<VoiceHandoffResponse>(`/voice/sessions/${encodeURIComponent(sessionId)}/handoff`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getVoiceTranscript: (sessionId: string) =>
    request<{
      session_id: string;
      agency_id: number;
      status: string;
      duration_seconds: number;
      messages: Array<{
        id: number;
        session_id: string;
        role: string;
        speaker_name?: string;
        content: string;
        tools_used: string[];
        embedded_properties: PropertyItem[];
        created_at: string;
      }>;
      summary?: any;
    }>(`/voice/sessions/${encodeURIComponent(sessionId)}/transcript`),

  getKnowledgeDocuments: () => request<KnowledgeDocument[]>('/knowledge/documents'),
  reindexKnowledgeBase: () =>
    request<{ status: string; indexed_chunks: number }>('/knowledge/reindex', {
      method: 'POST',
    }),
  queryKnowledgeBase: (query: string) =>
    request<{ query: string; available: boolean; sources: RetrievedSource[] }>(
      '/knowledge/search',
      {
        method: 'POST',
        body: JSON.stringify({ query }),
      }
    ),
  uploadKnowledgeDocument: (
    arg1: string | { filename: string; content?: string; content_base64?: string; file_base64?: string; title?: string; category?: string; property_id?: number },
    arg2?: string
  ) => {
    let bodyPayload: Record<string, any>;
    if (typeof arg1 === 'string') {
      bodyPayload = { filename: arg1, content: arg2 || '' };
    } else {
      bodyPayload = arg1;
    }
    return request<{ status: string; filename: string; indexed_chunks: number; document_id?: number }>(
      '/knowledge/upload',
      {
        method: 'POST',
        body: JSON.stringify(bodyPayload),
      }
    );
  },
  deleteKnowledgeDocument: (docId: number | string) =>
    request<{ status: string; message: string }>(`/knowledge/documents/${docId}`, {
      method: 'DELETE',
    }),
  calculateQuote: (payload: {
    seats: number;
    monthly_conversations: number;
    billing_cycle: 'monthly' | 'annual';
  }) =>
    request<{
      recommended_tier: string;
      monthly_price_usd: number;
      annual_total_usd: number;
      discount_percent: number;
      estimated_hours_saved_per_month: number;
      estimated_monthly_value_usd: number;
      roi_multiple: number;
      rationale: string;
    }>('/quotes/calculate', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  listWorkspaceUsers: () => request<AuthUser[]>('/auth/users'),
  getAgencyUsers: () => request<AuthUser[]>('/auth/users'),
  updateUserRole: (userId: number, role: UserRole) =>
    request<AuthUser>(`/auth/users/${userId}/role`, {
      method: 'PATCH',
      body: JSON.stringify({ role }),
    }),

  getPropertiesSummary: () => request<PropertySummary>('/properties/summary'),
  getProperties: (params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== null) {
        qs.set(k, String(v));
      }
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<PropertyListResponse>(`/properties${suffix}`);
  },
  getProperty: (propertyId: number) =>
    request<PropertyItem>(`/properties/${propertyId}`),
  createProperty: (payload: PropertyPayload) =>
    request<PropertyItem>('/properties', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateProperty: (propertyId: number, payload: Partial<PropertyPayload>) =>
    request<PropertyItem>(`/properties/${propertyId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  deleteProperty: (propertyId: number) =>
    request<{ status: string; property_id: number }>(`/properties/${propertyId}`, {
      method: 'DELETE',
    }),
  seedDemoProperties: () =>
    request<PropertyItem[]>('/properties/demo/seed', { method: 'POST' }),
  uploadPropertyImage: (
    propertyId: number,
    payload: {
      filename: string;
      mime_type: string;
      content_base64: string;
      caption?: string;
      is_primary?: boolean;
    }
  ) =>
    request<PropertyImage>(`/properties/${propertyId}/images`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deletePropertyImage: (propertyId: number, imageId: number) =>
    request<{ status: string; image_id: number }>(
      `/properties/${propertyId}/images/${imageId}`,
      { method: 'DELETE' }
    ),

  searchProperties: (params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== null) {
        qs.set(k, String(v));
      }
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<PropertyListResponse>(`/properties/search${suffix}`);
  },

  getSimilarProperties: (propertyId: number, limit = 4) =>
    request<SimilarPropertiesResponse>(
      `/properties/${propertyId}/similar?limit=${limit}`
    ),

  getLeadPropertyMatches: (leadId: number, minScore = 30, limit = 10) =>
    request<LeadPropertyMatchesResponse>(
      `/leads/${leadId}/property-matches?min_score=${minScore}&limit=${limit}`
    ),

  refreshLeadPropertyMatches: (leadId: number, minScore = 30, limit = 10) =>
    request<LeadPropertyMatchesResponse>(
      `/leads/${leadId}/property-matches/refresh?min_score=${minScore}&limit=${limit}`,
      { method: 'POST' }
    ),

  // Phase 8: Lead Intelligence & Predictive Scoring
  getLeadsIntelligence: (params?: {
    segment?: string;
    temperature?: string;
    status?: string;
    city?: string;
    assigned_rep_id?: number;
    sort_by?: string;
    sort_order?: string;
    page?: number;
    page_size?: number;
  }) => {
    const sp = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '' && v !== 'all') {
          sp.set(k, String(v));
        }
      });
    }
    const qs = sp.toString();
    return request<LeadIntelligenceListResponse>(`/intelligence/leads${qs ? `?${qs}` : ''}`);
  },
  getLeadIntelligence: (leadId: number) =>
    request<LeadIntelligenceItem>(`/intelligence/leads/${leadId}`),
  getLeadScoreHistory: (leadId: number) =>
    request<LeadScoreHistoryItem[]>(`/intelligence/leads/${leadId}/score-history`),
  recalculateLeadIntelligence: (leadId: number) =>
    request<LeadIntelligenceItem>(`/intelligence/leads/${leadId}/recalculate`, {
      method: 'POST',
    }),

  // Phase 8: Business Analytics & BI
  getSalesFunnel: (params?: Record<string, string | number | undefined>) => {
    const sp = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '' && v !== 'all') sp.set(k, String(v));
      });
    }
    const qs = sp.toString();
    return request<SalesFunnelResponse>(`/analytics/sales-funnel${qs ? `?${qs}` : ''}`);
  },
  getConversionAnalytics: (params?: Record<string, string | number | undefined>) => {
    const sp = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '' && v !== 'all') sp.set(k, String(v));
      });
    }
    const qs = sp.toString();
    return request<ConversionAnalyticsResponse>(`/analytics/conversions${qs ? `?${qs}` : ''}`);
  },
  getLeadSourcesAnalytics: (params?: Record<string, string | number | undefined>) => {
    const sp = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '' && v !== 'all') sp.set(k, String(v));
      });
    }
    const qs = sp.toString();
    return request<LeadSourceAnalyticsResponse>(`/analytics/lead-sources${qs ? `?${qs}` : ''}`);
  },
  getRepresentativesAnalytics: (params?: Record<string, string | number | undefined>) => {
    const sp = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '' && v !== 'all') sp.set(k, String(v));
      });
    }
    const qs = sp.toString();
    return request<RepPerformanceResponse>(`/analytics/representatives${qs ? `?${qs}` : ''}`);
  },
  getPropertyDemandAnalytics: (params?: Record<string, string | number | undefined>) => {
    const sp = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '' && v !== 'all') sp.set(k, String(v));
      });
    }
    const qs = sp.toString();
    return request<PropertyDemandResponse>(`/analytics/property-demand${qs ? `?${qs}` : ''}`);
  },
  getRevenueForecastAnalytics: (params?: Record<string, string | number | undefined>) => {
    const sp = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '' && v !== 'all') sp.set(k, String(v));
      });
    }
    const qs = sp.toString();
    return request<RevenueForecastResponse>(`/analytics/revenue-forecast${qs ? `?${qs}` : ''}`);
  },
  generateAIInsights: (payload: {
    question: string;
    start_date?: string;
    end_date?: string;
    city?: string;
    lead_source?: string;
    rep_id?: number;
  }) =>
    request<AIInsightsResponse>('/analytics/ai-insights', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // --- Phase 9: External Integrations, Communications, Automation & Calendar Sync ---
  getIntegrations: () => request<any[]>('/integrations'),
  connectWhatsApp: (payload: {
    phone_number_id: string;
    waba_id?: string;
    business_phone: string;
    access_token?: string;
    app_secret?: string;
    verify_token?: string;
  }) =>
    request<any>('/integrations/whatsapp/connect', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  configureEmail: (
    payload: {
      provider_type: 'smtp' | 'sendgrid' | 'resend';
      sender_email: string;
      sender_name?: string;
      smtp_host?: string;
      smtp_port?: number;
      smtp_username?: string;
      smtp_password?: string;
      use_tls?: boolean;
      api_key?: string;
    },
    verifyLive: boolean = true
  ) =>
    request<any>(`/integrations/email/configure?verify_live=${verifyLive ? 'true' : 'false'}`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  getGoogleCalendarConnectUrl: (payload?: {
    client_id?: string;
    client_secret?: string;
    redirect_uri?: string;
    calendar_id?: string;
  }) =>
    payload
      ? request<any>('/integrations/google-calendar/connect', {
          method: 'POST',
          body: JSON.stringify(payload),
        })
      : request<any>('/integrations/google-calendar/connect'),
  testIntegration: (
    provider: 'whatsapp' | 'email' | 'google_calendar',
    test_recipient?: string
  ) =>
    request<any>(`/integrations/${provider}/test`, {
      method: 'POST',
      body: JSON.stringify({ test_recipient }),
    }),
  disconnectIntegration: (provider: 'whatsapp' | 'email' | 'google_calendar') =>
    request<any>(`/integrations/${provider}/disconnect`, {
      method: 'DELETE',
    }),

  getCommunications: (params?: {
    channel?: string;
    status?: string;
    lead_id?: number;
    search?: string;
    limit?: number;
    offset?: number;
  }) => {
    const sp = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '' && v !== 'all') sp.set(k, String(v));
      });
    }
    const qs = sp.toString();
    return request<any>(`/communications${qs ? `?${qs}` : ''}`);
  },
  getCommunicationTemplates: (channel?: string) =>
    request<any[]>(`/communications/templates${channel ? `?channel=${channel}` : ''}`),
  createCommunicationTemplate: (payload: {
    name: string;
    channel: 'whatsapp' | 'email';
    category?: string;
    subject?: string;
    body: string;
    provider_template_name?: string;
    language_code?: string;
  }) =>
    request<any>('/communications/templates', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  sendWhatsAppMessage: (payload: {
    lead_id?: number;
    to_phone?: string;
    message_type: 'text' | 'template';
    body?: string;
    template_id?: number;
    template_name?: string;
    template_params?: string[];
    property_id?: number;
    idempotency_key?: string;
  }) =>
    request<any>('/communications/whatsapp/send', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  sendEmailMessage: (payload: {
    lead_id?: number;
    to_email?: string;
    subject: string;
    body: string;
    template_id?: number;
    property_id?: number;
    idempotency_key?: string;
  }) =>
    request<any>('/communications/email/send', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  retryCommunicationMessage: (messageId: number) =>
    request<any>(`/communications/${messageId}/retry`, {
      method: 'POST',
    }),

  getAutomationRules: () => request<any[]>('/automation/rules'),
  createAutomationRule: (payload: {
    name: string;
    trigger_event: string;
    channel: 'whatsapp' | 'email' | 'in_app';
    template_id?: number | null;
    delay_minutes?: number;
    require_rep_review?: boolean;
    is_enabled?: boolean;
  }) =>
    request<any>('/automation/rules', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  updateAutomationRule: (
    ruleId: number,
    payload: Partial<{
      name: string;
      trigger_event: string;
      channel: 'whatsapp' | 'email' | 'in_app';
      template_id: number | null;
      delay_minutes: number;
      require_rep_review: boolean;
      is_enabled: boolean;
    }>
  ) =>
    request<any>(`/automation/rules/${ruleId}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    }),
  toggleAutomationRule: (ruleId: number, is_enabled: boolean) =>
    request<any>(`/automation/rules/${ruleId}/toggle`, {
      method: 'PATCH',
      body: JSON.stringify({ is_enabled }),
    }),
  getAutomationHistory: (ruleId?: number) =>
    request<any[]>(`/automation/history${ruleId ? `?rule_id=${ruleId}` : ''}`),
  getAutomationJobs: () => request<any[]>('/automation/jobs'),
  runAutomationChecks: () =>
    request<any>('/automation/run-checks', {
      method: 'POST',
    }),

  getCalendarSyncStatus: () => request<any>('/calendar/status'),
  syncGoogleCalendar: (payload?: { appointment_id?: number; calendar_id?: string }) =>
    request<any>('/calendar/sync', {
      method: 'POST',
      body: JSON.stringify(payload || {}),
    }),
  disconnectGoogleCalendar: () =>
    request<any>('/calendar/disconnect', {
      method: 'POST',
    }),

  // --- Admin Property Approval, Publishing & Media ---
  getPendingPropertyApprovals: () => request<PropertyItem[]>('/properties/pending-approvals'),
  approveProperty: (propertyId: number, publish = true) =>
    request<PropertyItem>(`/properties/${propertyId}/approve?publish=${publish ? 'true' : 'false'}`, {
      method: 'POST',
    }),
  rejectProperty: (propertyId: number, reason?: string) =>
    request<PropertyItem>(`/properties/${propertyId}/reject`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),
  requestInfoProperty: (propertyId: number, reason?: string) =>
    request<PropertyItem>(`/properties/${propertyId}/request-info`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),
  togglePublishProperty: (propertyId: number, is_published: boolean) =>
    request<PropertyItem>(`/properties/${propertyId}/publish`, {
      method: 'PATCH',
      body: JSON.stringify({ is_published }),
    }),
  confirmAppointment: (appointmentId: number) =>
    request<Appointment>(`/appointments/${appointmentId}/confirm`, {
      method: 'POST',
    }),
  completeAppointment: (appointmentId: number, reason?: string) =>
    request<Appointment>(`/appointments/${appointmentId}/complete`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),
  getAdminOverview: () => request<AdminOverviewKPIs>('/admin/overview'),
  getAdminCustomers: (search?: string) =>
    request<RegisteredCustomerItem[]>(
      `/admin/customers${search ? `?search=${encodeURIComponent(search)}` : ''}`
    ),
  getAdminCustomerDetail: (userId: number) =>
    request<RegisteredCustomerDetail>(`/admin/customers/${userId}`),
  uploadPropertyMedia: (
    propertyId: number,
    payload: {
      media_type: 'video' | 'floor_plan' | 'brochure' | 'document';
      title: string;
      filename: string;
      mime_type: string;
      content_base64: string;
    }
  ) =>
    request<any>(`/properties/${propertyId}/media`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // --- Public Marketplace Endpoints ---
  getPublicHome: () => request<any>('/public/marketplace/home'),
  getPublicProperties: (params?: Record<string, string | number | boolean | undefined | null>) => {
    const sp = new URLSearchParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null && v !== '' && v !== 'all') {
          sp.set(k, String(v));
        }
      });
    }
    const qs = sp.toString();
    return request<any>(`/public/properties${qs ? `?${qs}` : ''}`);
  },
  getPublicPropertyDetail: (propertyId: number) =>
    request<any>(`/public/properties/${propertyId}`),
  submitPublicEnquiry: (payload: {
    property_id?: number;
    enquiry_type?: 'enquiry' | 'callback' | 'contact';
    full_name: string;
    email?: string;
    phone_number: string;
    message?: string;
    budget_max?: number;
    preferred_city?: string;
  }) =>
    request<any>('/public/enquiries', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  schedulePublicSiteVisit: (payload: {
    property_id?: number;
    full_name: string;
    email?: string;
    phone_number: string;
    scheduled_date: string;
    scheduled_time: string;
    notes?: string;
  }) =>
    request<any>('/public/site-visits', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  submitOwnerProperty: (payload: any) =>
    request<PropertyItem>('/public/property-submissions', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  publicAiChat: (session_id: string, message: string) =>
    request<ChatResponse>('/public/ai/chat', {
      method: 'POST',
      body: JSON.stringify({ session_id, message, channel: 'text' }),
    }),
  createPublicVoiceSession: (session_id?: string) =>
    request<VoiceSession>('/public/voice/sessions', {
      method: 'POST',
      body: JSON.stringify(session_id ? { session_id } : {}),
    }),
  sendPublicVoiceMessage: (sessionId: string, payload: { message: string; request_id?: string }) =>
    request<VoiceMessageResponse>(`/public/voice/sessions/${encodeURIComponent(sessionId)}/messages`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  // --- Buyer / User Portal Endpoints ---
  forgotPassword: (email: string) =>
    request<{ success: boolean; email_sent: boolean; message: string }>('/auth/forgot-password', {
      method: 'POST',
      body: JSON.stringify({ email }),
    }),
  resetPassword: (payload: { email: string; reset_token: string; new_password: string }) =>
    request<{ success: boolean; message: string }>('/auth/reset-password', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  changePassword: (current_password: string, new_password: string) =>
    request<any>('/auth/change-password', {
      method: 'POST',
      body: JSON.stringify({ current_password, new_password }),
    }),
  getBuyerOverview: () => request<any>('/buyer/overview'),
  getBuyerProfile: () => request<any>('/buyer/profile'),
  updateBuyerProfile: (name: string) =>
    request<any>('/buyer/profile', {
      method: 'PUT',
      body: JSON.stringify({ name }),
    }),
  getBuyerSavedProperties: () => request<PropertyItem[]>('/buyer/saved-properties'),
  saveProperty: (propertyId: number) =>
    request<any>(`/buyer/saved-properties/${propertyId}`, { method: 'POST' }),
  unsaveProperty: (propertyId: number) =>
    request<any>(`/buyer/saved-properties/${propertyId}`, { method: 'DELETE' }),
  getBuyerEnquiries: () => request<any[]>('/buyer/enquiries'),
  getBuyerAppointments: () => request<Appointment[]>('/buyer/appointments'),
  getBuyerSavedSearches: () => request<any[]>('/buyer/searches'),
  createBuyerSavedSearch: (payload: {
    title: string;
    query_text?: string;
    filters: Record<string, any>;
  }) =>
    request<any>('/buyer/searches', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  deleteBuyerSavedSearch: (searchId: number) =>
    request<any>(`/buyer/searches/${searchId}`, { method: 'DELETE' }),
  getBuyerSubmissions: () => request<PropertyItem[]>('/buyer/submissions'),
};
