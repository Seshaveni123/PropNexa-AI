export type LeadCategory = 'HOT' | 'WARM' | 'COLD' | 'UNQUALIFIED';
export type SentimentLabel = 'Positive' | 'Neutral' | 'Negative';
export type AppointmentStatus = 'Confirmed' | 'Completed' | 'Cancelled' | 'scheduled' | 'rescheduled' | 'no_show';

export type LeadStatus =
  | 'new'
  | 'contacted'
  | 'qualified'
  | 'site_visit'
  | 'negotiation'
  | 'converted'
  | 'lost';

export type LeadTemperature = 'hot' | 'warm' | 'cold';

export interface LeadActivity {
  id: number;
  agency_id: number;
  lead_id: number;
  user_id?: number | null;
  user_name?: string | null;
  activity_type: string;
  title: string;
  description?: string | null;
  details: Record<string, any>;
  created_at: string;
}

export interface LeadSummary {
  total_leads: number;
  new_leads: number;
  contacted_leads: number;
  qualified_leads: number;
  site_visit_leads: number;
  negotiation_leads: number;
  converted_leads: number;
  lost_leads: number;
  hot_leads: number;
  warm_leads: number;
  cold_leads: number;
  demo_leads: number;
  verified_leads: number;
}

export interface LeadListResponse {
  items: Lead[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface LeadPayload {
  full_name?: string;
  name?: string;
  email?: string;
  phone_number?: string;
  phone?: string;
  whatsapp_number?: string;
  budget_min?: number;
  budget_max?: number;
  budget?: string;
  preferred_city?: string;
  preferred_locality?: string;
  preferred_property_type?: string;
  preferred_bhk?: string;
  preferred_area_min?: number;
  preferred_area_max?: number;
  purpose?: string;
  lead_source?: string;
  lead_status?: string;
  lead_temperature?: string;
  assigned_rep_id?: number | null;
  notes?: string;
  is_demo?: boolean;
  company?: string;
  company_size?: string;
  product_interest?: string;
  requirements?: string;
  timeline?: string;
}

export interface Lead {
  id: number;
  agency_id?: number;
  full_name?: string;
  name: string | null;
  email: string | null;
  phone_number?: string | null;
  phone: string | null;
  whatsapp_number?: string | null;
  budget_min?: number | null;
  budget_max?: number | null;
  budget: string | null;
  preferred_city?: string | null;
  preferred_locality?: string | null;
  preferred_property_type?: string | null;
  preferred_bhk?: string | null;
  preferred_area_min?: number | null;
  preferred_area_max?: number | null;
  purpose?: 'buy' | 'invest' | string;
  lead_source?: string;
  lead_status?: LeadStatus | string;
  lead_temperature?: LeadTemperature | string;
  assigned_rep_id?: number | null;
  assigned_rep_name?: string | null;
  assigned_rep_email?: string | null;
  notes?: string | null;
  is_demo?: boolean;
  activity_count?: number;
  company: string | null;
  company_size: string | null;
  product_interest: string | null;
  requirements: string | null;
  timeline: string | null;
  lead_score: number;
  lead_category: LeadCategory;
  sentiment: SentimentLabel | null;
  urgency: string | null;
  objections: string[];
  whatsapp_opt_in?: boolean;
  email_opt_in?: boolean;
  opted_out?: boolean;
  opted_out_reason?: string | null;
  last_inbound_whatsapp_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface ConversationMessage {
  id: number;
  session_id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  tools_used?: string[];
  retrieved_sources?: RetrievedSource[];
  embedded_properties?: PropertyItem[];
  created_at: string;
}

export interface ConversationSession {
  session_id: string;
  lead_id: number | null;
  lead_name: string | null;
  company: string | null;
  channel: 'voice' | 'text';
  sentiment: SentimentLabel | null;
  message_count: number;
  started_at: string;
  last_message_at: string;
}

export interface RetrievedSource {
  document_name: string;
  chunk_id: string;
  score: number;
  excerpt: string;
}

export interface Appointment {
  id: number;
  agency_id?: number;
  lead_id: number;
  lead_name?: string | null;
  lead_phone?: string | null;
  company?: string | null;
  property_id?: number | null;
  property_title?: string | null;
  property_city?: string | null;
  assigned_rep_id?: number | null;
  assigned_rep_name?: string | null;
  appointment_type?: string;
  scheduled_date: string;
  scheduled_time: string;
  end_time?: string | null;
  location?: string | null;
  topic?: string | null;
  status: AppointmentStatus | string;
  notes?: string | null;
  reminder_minutes_before?: number;
  external_sync_status?: string | null;
  external_event_id?: string | null;
  created_at: string;
  updated_at?: string | null;
}

export type FollowUpType = 'call' | 'whatsapp' | 'email' | 'meeting' | 'site_visit' | 'general';
export type FollowUpPriority = 'low' | 'medium' | 'high' | 'urgent';
export type FollowUpStatus = 'pending' | 'completed' | 'missed' | 'cancelled';

export interface FollowUp {
  id: number;
  agency_id: number;
  lead_id: number;
  lead_name?: string | null;
  lead_phone?: string | null;
  lead_temperature?: string | null;
  lead_status?: string | null;
  assigned_rep_id?: number | null;
  assigned_rep_name?: string | null;
  title: string;
  description?: string | null;
  followup_type: FollowUpType;
  scheduled_date: string;
  scheduled_time: string;
  priority: FollowUpPriority;
  status: FollowUpStatus;
  reminder_minutes_before: number;
  completion_notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface FollowUpCreatePayload {
  lead_id: number;
  assigned_rep_id?: number | null;
  title: string;
  description?: string | null;
  followup_type?: FollowUpType;
  scheduled_date: string;
  scheduled_time?: string;
  priority?: FollowUpPriority;
  reminder_minutes_before?: number;
}

export interface FollowUpUpdatePayload {
  title?: string;
  description?: string | null;
  followup_type?: FollowUpType;
  scheduled_date?: string;
  scheduled_time?: string;
  priority?: FollowUpPriority;
  status?: FollowUpStatus;
  assigned_rep_id?: number | null;
  reminder_minutes_before?: number;
  completion_notes?: string | null;
}

export interface FollowUpListResponse {
  items: FollowUp[];
  total: number;
  today_count: number;
  overdue_count: number;
  upcoming_count: number;
  completed_count: number;
}

export interface FollowUpSuggestion {
  id: string;
  lead_id: number;
  lead_name: string;
  lead_phone?: string | null;
  lead_temperature: string;
  lead_status: string;
  suggested_title: string;
  suggested_type: string;
  suggested_priority: string;
  suggested_date: string;
  suggested_time: string;
  reason: string;
  context_source: string;
}

export interface NotificationItem {
  id: number;
  agency_id: number;
  user_id?: number | null;
  title: string;
  message: string;
  category: string;
  priority: string;
  link_url?: string | null;
  is_read: boolean;
  created_at: string;
}

export interface NotificationListResponse {
  items: NotificationItem[];
  unread_count: number;
  total: number;
}

export interface RepresentativeAvailability {
  rep_id: number;
  rep_name: string;
  date: string;
  available: boolean;
  booked_slots: string[];
  available_slots: string[];
}

export interface CallSummary {
  id: number;
  session_id: string;
  lead_id: number | null;
  customer_name: string | null;
  company: string | null;
  requirements: string | null;
  product_interest: string | null;
  budget: string | null;
  sentiment: SentimentLabel | null;
  lead_score: number | null;
  lead_category: LeadCategory | null;
  objections: string[];
  next_action: string | null;
  appointment_status: string | null;
  created_at: string;
}

export interface KnowledgeDocument {
  id: string;
  document_id?: number;
  property_id?: number | null;
  filename: string;
  title: string;
  category: string;
  file_type?: string;
  file_size?: number;
  chunk_count: number;
  character_count: number;
  status?: string;
  created_at?: string;
  updated_at: string;
}

export interface DateRangeMeta {
  start_date?: string | null;
  end_date?: string | null;
  applied_filters?: Record<string, any>;
}

export interface InsightHighlight {
  category: string;
  title: string;
  detail: string;
  priority: string;
  is_estimate: boolean;
}

export interface AnalyticsOverview {
  total_leads: number;
  hot_leads: number;
  warm_leads: number;
  cold_leads: number;
  total_appointments: number;
  confirmed_appointments: number;
  total_conversations: number;
  conversion_rate: number;
  average_lead_score: number;
  sentiment_distribution: {
    positive: number;
    neutral: number;
    negative: number;
  };
  recent_activity: Array<{
    id: string;
    type: 'lead' | 'appointment' | 'conversation' | 'summary';
    description: string;
    timestamp: string;
  }>;
  qualified_leads?: number;
  converted_leads?: number;
  lost_leads?: number;
  lead_conversion_rate?: number;
  active_pipeline_value?: number;
  weighted_pipeline_value?: number;
  pipeline_is_estimate?: boolean;
  overdue_followups?: number;
  site_visits_scheduled?: number;
  site_visits_completed?: number;
  acquisition_trends?: Array<{
    period: string;
    total_leads: number;
    converted: number;
    qualified: number;
  }>;
  insights?: InsightHighlight[];
  date_range?: DateRangeMeta;
}

export interface SystemHealth {
  status: 'online' | 'degraded' | 'offline';
  gemini_configured: boolean;
  database_connected: boolean;
  rag_indexed: boolean;
  checked_at: string;
  error?: string;
}

export interface LeadContextSchema {
  name: string | null;
  email: string | null;
  phone: string | null;
  company: string | null;
  company_size: string | null;
  product_interest: string | null;
  budget: string | null;
  requirements: string | null;
  timeline: string | null;
  lead_score: number | null;
  lead_category: LeadCategory | null;
  sentiment: SentimentLabel | null;
  objections: string[];
}

export interface ChatResponse {
  session_id: string;
  reply: string;
  tools_used: string[];
  retrieved_sources: RetrievedSource[];
  lead_context: LeadContextSchema;
  follow_up_intent: string | null;
  embedded_properties?: PropertyItem[];
}

export type VoiceLifecycleState =
  | 'idle'
  | 'connecting'
  | 'listening'
  | 'processing'
  | 'speaking'
  | 'interrupted'
  | 'completed'
  | 'error';

export interface VoiceSession {
  session_id: string;
  agency_id: number;
  lead_id?: number | null;
  lead_name?: string | null;
  channel: 'voice' | 'text';
  status: 'in_progress' | 'completed' | 'handed_off';
  duration_seconds: number;
  handoff_status?: string | null;
  handoff_reason?: string | null;
  assigned_rep_id?: number | null;
  assigned_rep_name?: string | null;
  started_at: string;
  last_message_at: string;
  message_count: number;
}

export interface VoiceMessageResponse {
  session_id: string;
  reply: string;
  tools_used: string[];
  retrieved_sources: RetrievedSource[];
  embedded_properties: PropertyItem[];
  lead_context: LeadContextSchema;
  duration_seconds: number;
  handoff_suggested: boolean;
}

export interface VoiceHandoffResponse {
  handoff_id: number;
  session_id: string;
  agency_id: number;
  lead_id?: number | null;
  status: 'assigned' | 'pending';
  reason: string;
  assigned_rep_id?: number | null;
  assigned_rep_name?: string | null;
  notes?: string | null;
  created_at: string;
  message: string;
}

export interface TranscriptEntry {
  id: string;
  role: 'user' | 'assistant' | 'error' | 'representative';
  speaker_name?: string;
  content: string;
  timestamp: string;
  toolsUsed?: string[];
  embeddedProperties?: PropertyItem[];
}

export interface LeadDetails {
  lead: Lead;
  activities?: LeadActivity[];
  qualification_breakdown: string[];
  model_disclaimer: string;
  appointments: Appointment[];
  summaries: CallSummary[];
}

export interface VoicePreferences {
  autoSpeak: boolean;
  speechRate: number;
  selectedVoiceURI: string;
  recognitionLang: string;
}

export type PropertyType =
  | 'Apartment'
  | 'Villa'
  | 'Independent House'
  | 'Plot'
  | 'Residential Plot'
  | 'Agricultural Land'
  | 'Commercial Property'
  | 'Office Space'
  | 'Shop'
  | 'Penthouse';

export type ListingPurpose = 'buy' | 'rent';
export type PropertyCategory = 'residential' | 'commercial' | 'plots_land';

export interface PropertyMediaAsset {
  id: number;
  property_id: number;
  agency_id: number;
  media_type: 'video' | 'floor_plan' | 'brochure' | 'document' | string;
  title: string;
  file_url: string;
  mime_type: string | null;
  file_size_bytes: number | null;
  created_at: string;
}

export type PropertyStatus =
  | 'Available'
  | 'Under Construction'
  | 'Sold'
  | 'Rented'
  | 'Inactive';

export type PossessionStatus =
  | 'Ready to Move'
  | 'Under Construction'
  | 'New Launch';

export interface PropertyImage {
  id: number;
  property_id: number;
  agency_id: number;
  image_url: string;
  caption: string | null;
  is_primary: boolean;
  is_demo: boolean;
  mime_type: string | null;
  file_size_bytes: number | null;
  sort_order: number;
  created_at: string;
}

export interface PropertyItem {
  id: number;
  agency_id: number;
  property_title: string;
  project_name: string;
  developer_name: string | null;
  property_type: PropertyType;
  listing_purpose?: ListingPurpose;
  property_category?: PropertyCategory;
  bhk: string | null;
  bathrooms?: number | null;
  built_up_area: number | null;
  carpet_area: number | null;
  price: number;
  price_per_sqft: number | null;
  city: string;
  locality: string;
  full_address: string | null;
  latitude: number | null;
  longitude: number | null;
  description: string | null;
  amenities: string[];
  furnishing_status: string | null;
  parking?: string | null;
  floor_number?: number | null;
  total_floors?: number | null;
  possession_status: PossessionStatus;
  possession_date: string | null;
  rera_number: string | null;
  property_status: PropertyStatus;
  approval_status?: 'pending' | 'approved' | 'rejected' | string;
  is_published?: boolean;
  submission_source?: string;
  owner_name?: string | null;
  owner_email?: string | null;
  owner_phone?: string | null;
  featured: boolean;
  is_demo: boolean;
  images: PropertyImage[];
  media_assets?: PropertyMediaAsset[];
  created_at: string;
  updated_at: string;
}

export interface PropertyPayload {
  property_title: string;
  project_name: string;
  developer_name?: string | null;
  property_type: PropertyType;
  listing_purpose?: ListingPurpose;
  property_category?: PropertyCategory;
  bhk?: string | null;
  bathrooms?: number | null;
  built_up_area?: number | null;
  carpet_area?: number | null;
  price: number;
  price_per_sqft?: number | null;
  city: string;
  locality: string;
  full_address?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  description?: string | null;
  amenities: string[];
  furnishing_status?: string | null;
  parking?: string | null;
  floor_number?: number | null;
  total_floors?: number | null;
  possession_status: PossessionStatus;
  possession_date?: string | null;
  rera_number?: string | null;
  property_status: PropertyStatus;
  featured: boolean;
  is_published?: boolean;
  is_demo: boolean;
}

export interface PropertyListResponse {
  items: PropertyItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface PropertySummary {
  total_properties: number;
  available_properties: number;
  under_construction_properties: number;
  sold_properties: number;
  demo_properties: number;
  verified_properties: number;
  published_properties?: number;
  pending_approvals_count?: number;
}

export interface PropertyMatchScore {
  property: PropertyItem;
  match_score: number;
  compatibility_tier: string;
  budget_score: number;
  location_score: number;
  property_type_score: number;
  bhk_score: number;
  area_score: number;
  other_score: number;
  matching_criteria: string[];
  unmatched_criteria: string[];
  missing_preferences: string[];
  explanation: string;
  disclaimer: string;
}

export interface LeadPropertyMatchesResponse {
  lead_id: number;
  lead_name: string;
  buyer_preferences: Record<string, any>;
  total_evaluated: number;
  matched_count: number;
  matches: PropertyMatchScore[];
  generated_at: string;
}

export interface SimilarPropertiesResponse {
  property_id: number;
  property_title: string;
  count: number;
  similar_properties: PropertyItem[];
}

// Phase 8: Lead Intelligence & Advanced Analytics Types
export interface ScoringFactor {
  factor: string;
  points: number;
  impact: 'positive' | 'negative';
  detail: string;
}

export interface EngagementIndicators {
  conversation_count: number;
  user_messages: number;
  total_activities: number;
  last_contact_days_ago: number | null;
  completed_followups: number;
  pending_followups: number;
  overdue_followups: number;
  site_visits_scheduled: number;
  site_visits_completed: number;
  sentiment?: string | null;
  property_matches_count: number;
}

export interface MLEvaluationMetrics {
  trained: boolean;
  model_name?: string | null;
  sample_count: number;
  positive_count: number;
  negative_count: number;
  train_size: number;
  test_size: number;
  precision?: number | null;
  recall?: number | null;
  f1_score?: number | null;
  roc_auc?: number | null;
  pr_auc?: number | null;
  status_note: string;
}

export interface ConversionPrediction {
  probability: number;
  percentage: number;
  category: LeadCategory;
  method: 'rule_based_estimate' | 'ml_logistic_regression' | 'measured_outcome';
  is_estimate: boolean;
  prediction_label: string;
  influencing_factors: string[];
  recommended_next_action: string;
  ml_evaluation?: MLEvaluationMetrics | null;
}

export interface LeadIntelligenceItem {
  lead_id: number;
  agency_id: number;
  lead_name: string;
  lead_status: string;
  lead_temperature: string;
  assigned_rep_id?: number | null;
  assigned_rep_name?: string | null;
  preferred_city?: string | null;
  preferred_locality?: string | null;
  preferred_bhk?: string | null;
  budget?: string | null;
  deal_value?: number | null;
  score: number;
  category: LeadCategory;
  explanation: string;
  positive_factors: ScoringFactor[];
  negative_factors: ScoringFactor[];
  missing_info: string[];
  engagement_indicators: EngagementIndicators;
  property_interest_summary: {
    preferred_city?: string | null;
    preferred_locality?: string | null;
    preferred_property_type?: string | null;
    preferred_bhk?: string | null;
    budget_display?: string | null;
    matched_properties_count: number;
    top_matched_property_title?: string | null;
    top_match_score?: number | null;
    properties_discussed: string[];
  };
  followup_performance: {
    total_followups: number;
    completed_count: number;
    pending_count: number;
    overdue_count: number;
    completion_rate_pct: number;
    next_scheduled_followup?: string | null;
  };
  conversion_prediction: ConversionPrediction;
  recommended_next_action: string;
  segments: string[];
  calculated_at: string;
  is_demo: boolean;
}

export interface LeadScoreHistoryItem {
  id: number;
  lead_id: number;
  score: number;
  previous_score?: number | null;
  score_delta: number;
  category: string;
  conversion_probability: number;
  prediction_method: string;
  positive_factors: Array<{ factor: string; points: number; impact: string; detail: string }>;
  negative_factors: Array<{ factor: string; points: number; impact: string; detail: string }>;
  missing_info: string[];
  explanation: string;
  trigger_event: string;
  created_at: string;
}

export interface LeadIntelligenceListResponse {
  items: LeadIntelligenceItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  segment_counts: Record<string, number>;
}

export interface FunnelStageItem {
  stage: string;
  label: string;
  count: number;
  conversion_from_previous_pct: number;
  drop_off_pct: number;
  avg_hours_in_stage?: number | null;
  duration_sample_count: number;
}

export interface SalesFunnelResponse {
  total_leads: number;
  overall_conversion_rate: number;
  biggest_drop_off_stage?: string | null;
  stages: FunnelStageItem[];
  weekly_trends: Array<{
    period: string;
    new_inquiries: number;
    contacted: number;
    qualified: number;
    site_visits: number;
    converted: number;
    lost: number;
  }>;
  monthly_trends: Array<{
    period: string;
    new_inquiries: number;
    contacted: number;
    qualified: number;
    site_visits: number;
    converted: number;
    lost: number;
  }>;
  methodology_note: string;
  date_range: DateRangeMeta;
}

export interface ConversionAnalyticsResponse {
  total_leads: number;
  converted_leads: number;
  lost_leads: number;
  active_leads: number;
  overall_conversion_rate: number;
  avg_days_to_convert?: number | null;
  trends: Array<{
    period: string;
    total_leads: number;
    converted_leads: number;
    lost_leads: number;
    conversion_rate: number;
  }>;
  date_range: DateRangeMeta;
}

export interface LeadSourceAnalyticsResponse {
  sources: Array<{
    source: string;
    total_leads: number;
    qualified_leads: number;
    site_visit_leads: number;
    converted_leads: number;
    conversion_rate: number;
    avg_lead_score: number;
  }>;
  best_performing_source?: string | null;
  date_range: DateRangeMeta;
}

export interface RepPerformanceResponse {
  representatives: Array<{
    rep_id: number;
    rep_name: string;
    rep_email: string;
    role: string;
    leads_assigned: number;
    leads_contacted: number;
    qualified_leads: number;
    followups_completed: number;
    overdue_followups: number;
    site_visits_scheduled: number;
    site_visits_completed: number;
    converted_leads: number;
    conversion_rate: number;
    avg_response_hours?: number | null;
    response_sample_count: number;
  }>;
  team_summary: {
    total_reps: number;
    total_assigned_leads: number;
    total_converted_leads: number;
    team_conversion_rate: number;
    total_followups_completed: number;
    total_overdue_followups: number;
    total_site_visits_scheduled: number;
    total_site_visits_completed: number;
  };
  activity_trends: Array<{
    date: string;
    followups_completed: number;
    site_visits: number;
  }>;
  rbac_scope: string;
  limitation_note: string;
  date_range: DateRangeMeta;
}

export interface PropertyDemandResponse {
  top_cities: Array<{
    name: string;
    city?: string | null;
    buyer_requests: number;
    available_verified_inventory: number;
    available_demo_inventory: number;
  }>;
  top_localities: Array<{
    name: string;
    city?: string | null;
    buyer_requests: number;
    available_verified_inventory: number;
    available_demo_inventory: number;
  }>;
  property_type_distribution: Array<{
    name: string;
    buyer_requests: number;
    available_inventory: number;
  }>;
  bhk_demand: Array<{
    name: string;
    buyer_requests: number;
    available_inventory: number;
  }>;
  budget_distribution: Array<{
    label: string;
    min_value: number;
    max_value?: number | null;
    buyer_count: number;
    property_count: number;
  }>;
  high_demand_properties: Array<{
    property_id: number;
    property_title: string;
    project_name: string;
    city: string;
    locality: string;
    bhk?: string | null;
    price: number;
    is_demo: boolean;
    matched_leads_count: number;
    site_visits_count: number;
    converted_count: number;
    interest_score: number;
    insight_tag?: string | null;
  }>;
  high_matches_low_visits: Array<any>;
  visits_low_conversion: Array<any>;
  inventory_breakdown: { verified_listings: number; demo_listings: number };
  methodology_note: string;
  date_range: DateRangeMeta;
}

export interface RevenueForecastResponse {
  converted_deal_value: number;
  converted_deals_with_recorded_value: number;
  total_converted_deals: number;
  potential_pipeline_value: number;
  weighted_pipeline_value: number;
  eligible_active_leads: number;
  forecasted_conversions: number;
  estimated_future_sales_value: number;
  monthly_trends: Array<{
    month: string;
    converted_value: number;
    potential_pipeline_value: number;
    weighted_pipeline_value: number;
    converted_count: number;
    active_opportunities: number;
  }>;
  assumptions: string[];
  is_estimate: boolean;
  date_range: DateRangeMeta;
}

export interface AIInsightsResponse {
  question: string;
  answer: string;
  metrics_used: Record<string, any>;
  date_range: DateRangeMeta;
  data_vs_estimates_note: string;
  recommended_actions: string[];
  generated_by: string;
}

// --- Phase 9: External Integrations & Communication Automation ---

export type IntegrationProvider = 'whatsapp' | 'email' | 'google_calendar';

export interface IntegrationConnectionItem {
  id?: number | null;
  agency_id: number;
  user_id?: number | null;
  provider: IntegrationProvider;
  status: string;
  display_label?: string | null;
  config: Record<string, any>;
  has_credentials: boolean;
  masked_credential_preview?: string | null;
  token_expires_at?: string | null;
  last_tested_at?: string | null;
  last_error?: string | null;
  updated_at?: string | null;
}

export interface IntegrationTestResponse {
  provider: string;
  success: boolean;
  status: string;
  detail: string;
  tested_at: string;
}

export interface CommunicationTemplateItem {
  id: number;
  agency_id: number;
  name: string;
  channel: 'whatsapp' | 'email' | string;
  category: string;
  subject?: string | null;
  body: string;
  provider_template_name?: string | null;
  language_code: string;
  approval_status: string;
  is_active: boolean;
  created_at: string;
}

export interface CommunicationMessageItem {
  id: number;
  agency_id: number;
  lead_id?: number | null;
  lead_name?: string | null;
  user_id?: number | null;
  sender_name?: string | null;
  channel: 'whatsapp' | 'email' | string;
  direction: 'outbound' | 'inbound' | string;
  provider: string;
  recipient_address: string;
  sender_address?: string | null;
  subject?: string | null;
  body: string;
  template_name?: string | null;
  external_message_id?: string | null;
  status: string;
  error_message?: string | null;
  retry_count: number;
  consent_verified: boolean;
  sent_at?: string | null;
  delivered_at?: string | null;
  read_at?: string | null;
  created_at: string;
}

export interface CommunicationListResponse {
  items: CommunicationMessageItem[];
  total: number;
  whatsapp_count: number;
  email_count: number;
  failed_count: number;
  pending_count: number;
}

export interface AutomationRuleItem {
  id: number;
  agency_id: number;
  name: string;
  trigger_event: string;
  channel: 'whatsapp' | 'email' | 'in_app' | string;
  template_id?: number | null;
  delay_minutes: number;
  require_rep_review: boolean;
  is_enabled: boolean;
  config: Record<string, any>;
  created_at: string;
  updated_at: string;
}

export interface AutomationExecutionLogItem {
  id: number;
  agency_id: number;
  rule_id?: number | null;
  lead_id?: number | null;
  appointment_id?: number | null;
  followup_id?: number | null;
  communication_message_id?: number | null;
  status: string;
  detail: string;
  created_at: string;
}

export interface BackgroundJobItem {
  id: number;
  agency_id: number;
  job_type: string;
  status: string;
  attempts: number;
  max_attempts: number;
  last_error?: string | null;
  next_run_at: string;
  created_at: string;
}

export interface CalendarSyncStatusResponse {
  provider: string;
  connected: boolean;
  status: string;
  account_email?: string | null;
  calendar_id: string;
  synced_appointments_count: number;
  failed_sync_count: number;
  last_error?: string | null;
  calendars: Array<Record<string, any>>;
}

// --- Public Marketplace & Buyer Portal ---

export interface PublicAgencyContact {
  agency_name: string;
  phone?: string | null;
  email?: string | null;
  city?: string | null;
  whatsapp_number?: string | null;
  whatsapp_configured: boolean;
}

export interface PublicCityStat {
  city: string;
  property_count: number;
}

export interface PublicHomeResponse {
  agency: PublicAgencyContact;
  featured_properties: PropertyItem[];
  newly_added: PropertyItem[];
  new_projects: PropertyItem[];
  recently_updated: PropertyItem[];
  cities: PublicCityStat[];
}

export interface PublicPropertyDocument {
  id: number;
  title: string;
  category: string;
  filename: string;
  file_type: string;
  updated_at: string;
}

export interface PublicPropertyDetailResponse {
  property: PropertyItem;
  similar_properties: PropertyItem[];
  documents: PublicPropertyDocument[];
  agency: PublicAgencyContact;
}

export interface BuyerEnquiryItem {
  id: number;
  enquiry_type: string;
  lead_status: string;
  interested_property_id?: number | null;
  interested_property_title?: string | null;
  preferred_city?: string | null;
  budget?: string | null;
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface SavedSearchItem {
  id: number;
  title: string;
  query_text?: string | null;
  filters: Record<string, any>;
  created_at: string;
}

export interface BuyerOverviewResponse {
  saved_count: number;
  enquiries_count: number;
  appointments_count: number;
  submissions_count: number;
  searches_count: number;
  recent_saved: PropertyItem[];
  recent_enquiries: BuyerEnquiryItem[];
  recent_appointments: Appointment[];
}

export interface AdminOverviewKPIs {
  total_properties: number;
  published_properties: number;
  pending_property_approvals: number;
  total_registered_users: number;
  new_users: number;
  total_enquiries: number;
  new_leads: number;
  hot_leads: number;
  warm_leads: number;
  cold_leads: number;
  pending_bookings: number;
  upcoming_site_visits: number;
  submitted_for_sale: number;
  submitted_for_rent: number;
}

export interface RegisteredCustomerItem {
  id: number;
  name: string;
  email: string;
  role: string;
  registration_date: string;
  enquiries_count: number;
  saved_count: number;
  submissions_count: number;
  bookings_count: number;
  last_activity_at: string;
}

export interface RegisteredCustomerDetail {
  user: {
    id: number;
    name: string;
    email: string;
    registration_date: string;
  };
  saved_properties: PropertyItem[];
  enquiries: BuyerEnquiryItem[];
  bookings: Appointment[];
  submissions: PropertyItem[];
  activities: Array<{
    id: number;
    lead_id: number;
    activity_type: string;
    title: string;
    description?: string | null;
    created_at: string;
  }>;
}

