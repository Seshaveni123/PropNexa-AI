from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


LeadCategoryLiteral = Literal["HOT", "WARM", "COLD", "UNQUALIFIED"]
SentimentLiteral = Literal["Positive", "Neutral", "Negative"]
AppointmentStatusLiteral = Literal["Confirmed", "Completed", "Cancelled"]


from app.schemas.lead import (
    LeadActivityCreate,
    LeadActivityResponse,
    LeadAssignRequest,
    LeadCreate,
    LeadDetailsResponse,
    LeadListResponse,
    LeadResponse,
    LeadStatusUpdate,
    LeadSummaryResponse,
    LeadUpdate,
)


class AppointmentCreate(BaseModel):
    """Request payload for booking a confirmed appointment or site visit."""

    lead_id: int = Field(gt=0)
    scheduled_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    scheduled_time: str = Field(min_length=4, max_length=20)
    topic: Optional[str] = Field(default=None, max_length=255)
    property_id: Optional[int] = None
    assigned_rep_id: Optional[int] = None
    appointment_type: Optional[str] = "site_visit"
    end_time: Optional[str] = None
    location: Optional[str] = None
    notes: Optional[str] = None
    reminder_minutes_before: Optional[int] = 60


class AppointmentUpdate(BaseModel):
    property_id: Optional[int] = None
    assigned_rep_id: Optional[int] = None
    appointment_type: Optional[str] = None
    scheduled_date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    scheduled_time: Optional[str] = Field(None, min_length=4, max_length=20)
    end_time: Optional[str] = None
    location: Optional[str] = None
    topic: Optional[str] = None
    status: Optional[str] = None
    notes: Optional[str] = None
    reminder_minutes_before: Optional[int] = None


class AppointmentCancelRequest(BaseModel):
    reason: Optional[str] = None


class AppointmentResponse(BaseModel):
    """Serialized appointment record."""

    id: int
    agency_id: Optional[int] = 1
    lead_id: int
    lead_name: Optional[str] = None
    lead_phone: Optional[str] = None
    company: Optional[str] = None
    property_id: Optional[int] = None
    property_title: Optional[str] = None
    property_city: Optional[str] = None
    assigned_rep_id: Optional[int] = None
    assigned_rep_name: Optional[str] = None
    appointment_type: Optional[str] = "site_visit"
    scheduled_date: str
    scheduled_time: str
    end_time: Optional[str] = None
    location: Optional[str] = None
    topic: Optional[str] = None
    status: str
    notes: Optional[str] = None
    reminder_minutes_before: Optional[int] = 60
    external_sync_status: Optional[str] = None
    external_event_id: Optional[str] = None
    created_at: datetime
    updated_at: Optional[datetime] = None


class AppointmentSlotsResponse(BaseModel):
    """Available time slots for a target date."""

    date: str
    available_slots: List[str]


class RepresentativeAvailabilityResponse(BaseModel):
    rep_id: int
    rep_name: str
    date: str
    available: bool
    booked_slots: List[str]
    available_slots: List[str]


class CallSummaryResponse(BaseModel):
    """Serialized structured call summary."""

    id: int
    session_id: str
    lead_id: Optional[int] = None
    customer_name: Optional[str] = None
    company: Optional[str] = None
    requirements: Optional[str] = None
    product_interest: Optional[str] = None
    budget: Optional[str] = None
    sentiment: Optional[str] = None
    lead_score: Optional[int] = None
    lead_category: Optional[str] = None
    objections: List[str] = Field(default_factory=list)
    next_action: Optional[str] = None
    appointment_status: Optional[str] = None
    created_at: datetime


class SentimentDistribution(BaseModel):
    positive: int = 0
    neutral: int = 0
    negative: int = 0




class ActivityItem(BaseModel):
    id: str
    type: Literal["lead", "appointment", "conversation", "summary"]
    description: str
    timestamp: datetime


class AnalyticsOverviewResponse(BaseModel):
    """Real database-derived analytics overview."""

    total_leads: int = 0
    hot_leads: int = 0
    warm_leads: int = 0
    cold_leads: int = 0
    total_appointments: int = 0
    confirmed_appointments: int = 0
    total_conversations: int = 0
    conversion_rate: float = 0.0
    average_lead_score: float = 0.0
    sentiment_distribution: SentimentDistribution = Field(default_factory=SentimentDistribution)
    recent_activity: List[ActivityItem] = Field(default_factory=list)
