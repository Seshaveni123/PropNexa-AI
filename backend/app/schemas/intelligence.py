from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class ScoringFactor(BaseModel):
    factor: str
    points: int
    impact: Literal["positive", "negative"]
    detail: str


class EngagementIndicators(BaseModel):
    conversation_count: int = 0
    user_messages: int = 0
    total_activities: int = 0
    last_contact_days_ago: Optional[int] = None
    completed_followups: int = 0
    pending_followups: int = 0
    overdue_followups: int = 0
    site_visits_scheduled: int = 0
    site_visits_completed: int = 0
    sentiment: Optional[str] = None
    property_matches_count: int = 0


class MLEvaluationMetrics(BaseModel):
    trained: bool = False
    model_name: Optional[str] = None
    sample_count: int = 0
    positive_count: int = 0
    negative_count: int = 0
    train_size: int = 0
    test_size: int = 0
    precision: Optional[float] = None
    recall: Optional[float] = None
    f1_score: Optional[float] = None
    roc_auc: Optional[float] = None
    pr_auc: Optional[float] = None
    status_note: str = ""


class ConversionPrediction(BaseModel):
    probability: float = Field(..., ge=0.0, le=1.0)
    percentage: int = Field(..., ge=0, le=100)
    category: str
    method: Literal["rule_based_estimate", "ml_logistic_regression", "measured_outcome"]
    is_estimate: bool = True
    prediction_label: str
    influencing_factors: List[str] = Field(default_factory=list)
    recommended_next_action: str
    ml_evaluation: Optional[MLEvaluationMetrics] = None


class PropertyInterestSummary(BaseModel):
    preferred_city: Optional[str] = None
    preferred_locality: Optional[str] = None
    preferred_property_type: Optional[str] = None
    preferred_bhk: Optional[str] = None
    budget_display: Optional[str] = None
    matched_properties_count: int = 0
    top_matched_property_title: Optional[str] = None
    top_match_score: Optional[int] = None
    properties_discussed: List[str] = Field(default_factory=list)


class FollowUpPerformanceSummary(BaseModel):
    total_followups: int = 0
    completed_count: int = 0
    pending_count: int = 0
    overdue_count: int = 0
    completion_rate_pct: float = 0.0
    next_scheduled_followup: Optional[str] = None


class LeadIntelligenceResponse(BaseModel):
    lead_id: int
    agency_id: int
    lead_name: str
    lead_status: str
    lead_temperature: str
    assigned_rep_id: Optional[int] = None
    assigned_rep_name: Optional[str] = None
    preferred_city: Optional[str] = None
    preferred_locality: Optional[str] = None
    preferred_bhk: Optional[str] = None
    budget: Optional[str] = None
    deal_value: Optional[float] = None

    score: int = Field(..., ge=0, le=100)
    category: Literal["HOT", "WARM", "COLD"]
    explanation: str
    positive_factors: List[ScoringFactor] = Field(default_factory=list)
    negative_factors: List[ScoringFactor] = Field(default_factory=list)
    missing_info: List[str] = Field(default_factory=list)

    engagement_indicators: EngagementIndicators
    property_interest_summary: PropertyInterestSummary
    followup_performance: FollowUpPerformanceSummary
    conversion_prediction: ConversionPrediction
    recommended_next_action: str
    segments: List[str] = Field(default_factory=list)
    calculated_at: datetime
    is_demo: bool = False


class LeadScoreHistoryItem(BaseModel):
    id: int
    lead_id: int
    score: int
    previous_score: Optional[int] = None
    score_delta: int = 0
    category: str
    conversion_probability: float
    prediction_method: str
    positive_factors: List[Dict[str, Any]] = Field(default_factory=list)
    negative_factors: List[Dict[str, Any]] = Field(default_factory=list)
    missing_info: List[str] = Field(default_factory=list)
    explanation: str
    trigger_event: str
    created_at: datetime


class LeadIntelligenceListResponse(BaseModel):
    items: List[LeadIntelligenceResponse]
    total: int
    page: int = 1
    page_size: int = 20
    total_pages: int = 1
    segment_counts: Dict[str, int] = Field(default_factory=dict)
