from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from app.schemas.crm import ActivityItem, SentimentDistribution


class DateRangeMeta(BaseModel):
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    applied_filters: Dict[str, Any] = Field(default_factory=dict)


class InsightHighlight(BaseModel):
    category: str
    title: str
    detail: str
    priority: str = "medium"
    is_estimate: bool = False


class AdvancedAnalyticsOverviewResponse(BaseModel):
    """Backward-compatible + Phase 8 executive analytics overview."""

    # Core Stage 2 / existing fields (preserved)
    total_leads: int = 0
    hot_leads: int = 0
    warm_leads: int = 0
    cold_leads: int = 0
    total_appointments: int = 0
    confirmed_appointments: int = 0
    total_conversations: int = 0
    conversion_rate: float = 0.0  # Preserved for backward compat (confirmed appts / total leads or lead conversion)
    average_lead_score: float = 0.0
    sentiment_distribution: SentimentDistribution = Field(default_factory=SentimentDistribution)
    recent_activity: List[ActivityItem] = Field(default_factory=list)

    # Phase 8 real estate executive extensions
    qualified_leads: int = 0
    converted_leads: int = 0
    lost_leads: int = 0
    lead_conversion_rate: float = 0.0
    active_pipeline_value: float = 0.0
    weighted_pipeline_value: float = 0.0
    pipeline_is_estimate: bool = True
    overdue_followups: int = 0
    site_visits_scheduled: int = 0
    site_visits_completed: int = 0
    acquisition_trends: List[Dict[str, Any]] = Field(default_factory=list)
    insights: List[InsightHighlight] = Field(default_factory=list)
    date_range: DateRangeMeta = Field(default_factory=DateRangeMeta)


class FunnelStageItem(BaseModel):
    stage: str
    label: str
    count: int = 0
    conversion_from_previous_pct: float = 0.0
    drop_off_pct: float = 0.0
    avg_hours_in_stage: Optional[float] = None
    duration_sample_count: int = 0


class FunnelTrendPoint(BaseModel):
    period: str
    new_inquiries: int = 0
    contacted: int = 0
    qualified: int = 0
    site_visits: int = 0
    converted: int = 0
    lost: int = 0


class SalesFunnelResponse(BaseModel):
    total_leads: int = 0
    overall_conversion_rate: float = 0.0
    biggest_drop_off_stage: Optional[str] = None
    stages: List[FunnelStageItem] = Field(default_factory=list)
    weekly_trends: List[FunnelTrendPoint] = Field(default_factory=list)
    monthly_trends: List[FunnelTrendPoint] = Field(default_factory=list)
    methodology_note: str
    date_range: DateRangeMeta = Field(default_factory=DateRangeMeta)


class ConversionTrendPoint(BaseModel):
    period: str
    total_leads: int = 0
    converted_leads: int = 0
    lost_leads: int = 0
    conversion_rate: float = 0.0


class ConversionAnalyticsResponse(BaseModel):
    total_leads: int = 0
    converted_leads: int = 0
    lost_leads: int = 0
    active_leads: int = 0
    overall_conversion_rate: float = 0.0
    avg_days_to_convert: Optional[float] = None
    trends: List[ConversionTrendPoint] = Field(default_factory=list)
    date_range: DateRangeMeta = Field(default_factory=DateRangeMeta)


class LeadSourcePerformanceItem(BaseModel):
    source: str
    total_leads: int = 0
    qualified_leads: int = 0
    site_visit_leads: int = 0
    converted_leads: int = 0
    conversion_rate: float = 0.0
    avg_lead_score: float = 0.0


class LeadSourceAnalyticsResponse(BaseModel):
    sources: List[LeadSourcePerformanceItem] = Field(default_factory=list)
    best_performing_source: Optional[str] = None
    date_range: DateRangeMeta = Field(default_factory=DateRangeMeta)


class RepPerformanceItem(BaseModel):
    rep_id: int
    rep_name: str
    rep_email: str
    role: str
    leads_assigned: int = 0
    leads_contacted: int = 0
    qualified_leads: int = 0
    followups_completed: int = 0
    overdue_followups: int = 0
    site_visits_scheduled: int = 0
    site_visits_completed: int = 0
    converted_leads: int = 0
    conversion_rate: float = 0.0
    avg_response_hours: Optional[float] = None
    response_sample_count: int = 0


class TeamPerformanceSummary(BaseModel):
    total_reps: int = 0
    total_assigned_leads: int = 0
    total_converted_leads: int = 0
    team_conversion_rate: float = 0.0
    total_followups_completed: int = 0
    total_overdue_followups: int = 0
    total_site_visits_scheduled: int = 0
    total_site_visits_completed: int = 0


class RepPerformanceResponse(BaseModel):
    representatives: List[RepPerformanceItem] = Field(default_factory=list)
    team_summary: TeamPerformanceSummary
    activity_trends: List[Dict[str, Any]] = Field(default_factory=list)
    rbac_scope: str = "agency_wide"
    limitation_note: str
    date_range: DateRangeMeta = Field(default_factory=DateRangeMeta)


class LocationDemandItem(BaseModel):
    name: str
    city: Optional[str] = None
    buyer_requests: int = 0
    available_verified_inventory: int = 0
    available_demo_inventory: int = 0


class CategoryCountItem(BaseModel):
    name: str
    buyer_requests: int = 0
    available_inventory: int = 0


class BudgetBucketItem(BaseModel):
    label: str
    min_value: float
    max_value: Optional[float] = None
    buyer_count: int = 0
    property_count: int = 0


class PropertyDemandHighlight(BaseModel):
    property_id: int
    property_title: str
    project_name: str
    city: str
    locality: str
    bhk: Optional[str] = None
    price: float
    is_demo: bool
    matched_leads_count: int = 0
    discussed_count: int = 0
    site_visits_count: int = 0
    converted_count: int = 0
    interest_score: int = 0
    insight_tag: Optional[str] = None


class PropertyDemandResponse(BaseModel):
    top_cities: List[LocationDemandItem] = Field(default_factory=list)
    top_localities: List[LocationDemandItem] = Field(default_factory=list)
    property_type_distribution: List[CategoryCountItem] = Field(default_factory=list)
    bhk_demand: List[CategoryCountItem] = Field(default_factory=list)
    budget_distribution: List[BudgetBucketItem] = Field(default_factory=list)
    high_demand_properties: List[PropertyDemandHighlight] = Field(default_factory=list)
    high_matches_low_visits: List[PropertyDemandHighlight] = Field(default_factory=list)
    visits_low_conversion: List[PropertyDemandHighlight] = Field(default_factory=list)
    inventory_breakdown: Dict[str, int] = Field(default_factory=dict)
    methodology_note: str
    date_range: DateRangeMeta = Field(default_factory=DateRangeMeta)


class MonthlyPipelineTrendPoint(BaseModel):
    month: str
    converted_value: float = 0.0
    potential_pipeline_value: float = 0.0
    weighted_pipeline_value: float = 0.0
    converted_count: int = 0
    active_opportunities: int = 0


class RevenueForecastResponse(BaseModel):
    converted_deal_value: float = 0.0
    converted_deals_with_recorded_value: int = 0
    total_converted_deals: int = 0
    potential_pipeline_value: float = 0.0
    weighted_pipeline_value: float = 0.0
    eligible_active_leads: int = 0
    forecasted_conversions: float = 0.0
    estimated_future_sales_value: float = 0.0
    monthly_trends: List[MonthlyPipelineTrendPoint] = Field(default_factory=list)
    assumptions: List[str] = Field(default_factory=list)
    is_estimate: bool = True
    date_range: DateRangeMeta = Field(default_factory=DateRangeMeta)


class AIInsightsRequest(BaseModel):
    question: str = Field(..., min_length=2, max_length=1000)
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    city: Optional[str] = None
    lead_source: Optional[str] = None
    rep_id: Optional[int] = None


class AIInsightsResponse(BaseModel):
    question: str
    answer: str
    metrics_used: Dict[str, Any] = Field(default_factory=dict)
    date_range: DateRangeMeta = Field(default_factory=DateRangeMeta)
    data_vs_estimates_note: str
    recommended_actions: List[str] = Field(default_factory=list)
    generated_by: str = "backend_analytics_gemini"
