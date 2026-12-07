from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class LeadBase(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=160)
    name: Optional[str] = Field(default=None, max_length=120)
    email: Optional[str] = Field(default=None, max_length=255)
    phone_number: Optional[str] = Field(default=None, max_length=50)
    phone: Optional[str] = Field(default=None, max_length=50)
    whatsapp_number: Optional[str] = Field(default=None, max_length=50)

    # Real Estate Requirements
    budget_min: Optional[float] = Field(default=None, ge=0)
    budget_max: Optional[float] = Field(default=None, ge=0)
    budget: Optional[str] = Field(default=None, max_length=120)
    preferred_city: Optional[str] = Field(default=None, max_length=100)
    preferred_locality: Optional[str] = Field(default=None, max_length=160)
    preferred_property_type: Optional[str] = Field(default=None, max_length=60)
    preferred_bhk: Optional[str] = Field(default=None, max_length=24)
    preferred_area_min: Optional[float] = Field(default=None, ge=0)
    preferred_area_max: Optional[float] = Field(default=None, ge=0)
    purpose: str = Field(default="buy", max_length=32)

    # CRM Pipeline Attributes
    lead_source: str = Field(default="website", max_length=50)
    lead_status: str = Field(default="new", max_length=40)
    lead_temperature: str = Field(default="warm", max_length=20)
    assigned_rep_id: Optional[int] = None
    notes: Optional[str] = None
    is_demo: bool = False
    deal_value: Optional[float] = Field(default=None, ge=0)
    whatsapp_opt_in: bool = True
    email_opt_in: bool = True
    opted_out: bool = False

    # Legacy attributes
    company: Optional[str] = Field(default=None, max_length=160)
    company_size: Optional[str] = Field(default=None, max_length=80)
    product_interest: Optional[str] = Field(default=None, max_length=160)
    requirements: Optional[str] = None
    timeline: Optional[str] = Field(default=None, max_length=120)


class LeadCreate(LeadBase):
    pass


class LeadUpdate(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=160)
    name: Optional[str] = Field(default=None, max_length=120)
    email: Optional[str] = Field(default=None, max_length=255)
    phone_number: Optional[str] = Field(default=None, max_length=50)
    phone: Optional[str] = Field(default=None, max_length=50)
    whatsapp_number: Optional[str] = Field(default=None, max_length=50)
    budget_min: Optional[float] = Field(default=None, ge=0)
    budget_max: Optional[float] = Field(default=None, ge=0)
    budget: Optional[str] = Field(default=None, max_length=120)
    preferred_city: Optional[str] = Field(default=None, max_length=100)
    preferred_locality: Optional[str] = Field(default=None, max_length=160)
    preferred_property_type: Optional[str] = Field(default=None, max_length=60)
    preferred_bhk: Optional[str] = Field(default=None, max_length=24)
    preferred_area_min: Optional[float] = Field(default=None, ge=0)
    preferred_area_max: Optional[float] = Field(default=None, ge=0)
    purpose: Optional[str] = Field(default=None, max_length=32)
    lead_source: Optional[str] = Field(default=None, max_length=50)
    lead_status: Optional[str] = Field(default=None, max_length=40)
    lead_temperature: Optional[str] = Field(default=None, max_length=20)
    assigned_rep_id: Optional[int] = None
    notes: Optional[str] = None
    is_demo: Optional[bool] = None
    deal_value: Optional[float] = Field(default=None, ge=0)
    whatsapp_opt_in: Optional[bool] = None
    email_opt_in: Optional[bool] = None
    opted_out: Optional[bool] = None
    opted_out_reason: Optional[str] = Field(default=None, max_length=255)

    # Scoring & Sentiment
    company: Optional[str] = Field(default=None, max_length=160)
    company_size: Optional[str] = Field(default=None, max_length=80)
    product_interest: Optional[str] = Field(default=None, max_length=160)
    requirements: Optional[str] = None
    timeline: Optional[str] = Field(default=None, max_length=120)
    lead_score: Optional[int] = Field(default=None, ge=0, le=100)
    lead_category: Optional[str] = Field(default=None, max_length=24)
    sentiment: Optional[str] = Field(default=None, max_length=24)
    urgency: Optional[str] = Field(default=None, max_length=40)
    objections: Optional[List[str]] = None


class LeadStatusUpdate(BaseModel):
    lead_status: str = Field(..., max_length=40)
    notes: Optional[str] = None


class LeadAssignRequest(BaseModel):
    assigned_rep_id: Optional[int] = None
    notes: Optional[str] = None


class LeadActivityCreate(BaseModel):
    activity_type: str = Field(..., max_length=50)
    title: str = Field(..., max_length=255)
    description: Optional[str] = None
    details: Optional[Dict[str, Any]] = None


class LeadActivityResponse(BaseModel):
    id: int
    agency_id: int
    lead_id: int
    user_id: Optional[int] = None
    user_name: Optional[str] = None
    activity_type: str
    title: str
    description: Optional[str] = None
    details: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LeadResponse(BaseModel):
    id: int
    agency_id: int
    full_name: str
    name: str
    email: Optional[str] = None
    phone_number: Optional[str] = None
    phone: Optional[str] = None
    whatsapp_number: Optional[str] = None

    budget_min: Optional[float] = None
    budget_max: Optional[float] = None
    budget: Optional[str] = None
    preferred_city: Optional[str] = None
    preferred_locality: Optional[str] = None
    preferred_property_type: Optional[str] = None
    preferred_bhk: Optional[str] = None
    preferred_area_min: Optional[float] = None
    preferred_area_max: Optional[float] = None
    purpose: str = "buy"

    lead_source: str = "website"
    lead_status: str = "new"
    lead_temperature: str = "warm"
    assigned_rep_id: Optional[int] = None
    assigned_rep_name: Optional[str] = None
    assigned_rep_email: Optional[str] = None
    notes: Optional[str] = None
    is_demo: bool = False

    company: Optional[str] = None
    company_size: Optional[str] = None
    product_interest: Optional[str] = None
    requirements: Optional[str] = None
    timeline: Optional[str] = None
    lead_score: int = 0
    lead_category: str = "UNQUALIFIED"
    sentiment: Optional[str] = None
    urgency: Optional[str] = None
    objections: List[str] = Field(default_factory=list)
    deal_value: Optional[float] = None
    converted_at: Optional[datetime] = None
    whatsapp_opt_in: bool = True
    email_opt_in: bool = True
    opted_out: bool = False
    opted_out_reason: Optional[str] = None
    last_inbound_whatsapp_at: Optional[datetime] = None
    activity_count: int = 0

    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LeadListResponse(BaseModel):
    items: List[LeadResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class LeadSummaryResponse(BaseModel):
    total_leads: int = 0
    new_leads: int = 0
    contacted_leads: int = 0
    qualified_leads: int = 0
    site_visit_leads: int = 0
    negotiation_leads: int = 0
    converted_leads: int = 0
    lost_leads: int = 0
    hot_leads: int = 0
    warm_leads: int = 0
    cold_leads: int = 0
    demo_leads: int = 0
    verified_leads: int = 0


class LeadDetailsResponse(BaseModel):
    lead: LeadResponse
    activities: List[LeadActivityResponse] = Field(default_factory=list)
    appointments: List[Any] = Field(default_factory=list)
    summaries: List[Any] = Field(default_factory=list)
    qualification_breakdown: List[str] = Field(default_factory=list)
    model_disclaimer: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
