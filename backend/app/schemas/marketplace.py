from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.schemas.crm import AppointmentResponse
from app.schemas.property import PropertyImageUploadRequest, PropertyResponse


class PublicCityStat(BaseModel):
    city: str
    property_count: int


class PublicAgencyContact(BaseModel):
    agency_name: str
    phone: Optional[str] = None
    email: Optional[str] = None
    city: Optional[str] = None
    whatsapp_number: Optional[str] = None
    whatsapp_configured: bool = False


class PublicHomeResponse(BaseModel):
    agency: PublicAgencyContact
    featured_properties: List[PropertyResponse] = Field(default_factory=list)
    newly_added: List[PropertyResponse] = Field(default_factory=list)
    new_projects: List[PropertyResponse] = Field(default_factory=list)
    recently_updated: List[PropertyResponse] = Field(default_factory=list)
    cities: List[PublicCityStat] = Field(default_factory=list)


class PublicPropertyDocument(BaseModel):
    id: int
    title: str
    category: str
    filename: str
    file_type: str
    updated_at: datetime


class PublicPropertyDetailResponse(BaseModel):
    property: PropertyResponse
    similar_properties: List[PropertyResponse] = Field(default_factory=list)
    documents: List[PublicPropertyDocument] = Field(default_factory=list)
    agency: PublicAgencyContact


class PublicEnquiryRequest(BaseModel):
    property_id: Optional[int] = None
    enquiry_type: Literal["enquiry", "callback", "contact"] = "enquiry"
    full_name: str = Field(min_length=2, max_length=160)
    email: Optional[str] = Field(default=None, max_length=255)
    phone_number: str = Field(min_length=6, max_length=50)
    message: Optional[str] = Field(default=None, max_length=2000)
    budget_max: Optional[float] = Field(default=None, ge=0)
    preferred_city: Optional[str] = Field(default=None, max_length=100)


class PublicEnquiryResponse(BaseModel):
    success: bool = True
    lead_id: int
    enquiry_type: str
    message: str


class PublicSiteVisitRequest(BaseModel):
    property_id: Optional[int] = None
    full_name: str = Field(min_length=2, max_length=160)
    email: Optional[str] = Field(default=None, max_length=255)
    phone_number: str = Field(min_length=6, max_length=50)
    scheduled_date: str = Field(..., pattern=r"^\d{4}-\d{2}-\d{2}$")
    scheduled_time: str = Field(..., min_length=4, max_length=20)
    notes: Optional[str] = Field(default=None, max_length=1000)


class OwnerPropertySubmissionRequest(BaseModel):
    property_title: str = Field(min_length=3, max_length=200)
    project_name: Optional[str] = Field(default=None, max_length=160)
    property_type: Literal[
        "Apartment",
        "Villa",
        "Independent House",
        "Plot",
        "Residential Plot",
        "Agricultural Land",
        "Commercial Property",
        "Office Space",
        "Shop",
        "Penthouse",
    ]
    listing_purpose: Literal["buy", "rent"] = "buy"
    bhk: Optional[str] = Field(default=None, max_length=24)
    bathrooms: Optional[int] = Field(default=None, ge=0, le=50)
    built_up_area: Optional[float] = Field(default=None, gt=0, le=1000000)
    carpet_area: Optional[float] = Field(default=None, gt=0, le=1000000)
    price: float = Field(gt=0, le=100000000000)
    city: str = Field(min_length=2, max_length=100)
    locality: str = Field(min_length=2, max_length=160)
    full_address: Optional[str] = Field(default=None, max_length=1000)
    furnishing_status: Optional[str] = Field(default=None, max_length=60)
    parking: Optional[str] = Field(default=None, max_length=60)
    possession_status: Literal["Ready to Move", "Under Construction", "New Launch"] = "Ready to Move"
    rera_number: Optional[str] = Field(default=None, max_length=120)
    amenities: List[str] = Field(default_factory=list)
    description: Optional[str] = Field(default=None, max_length=5000)
    owner_name: str = Field(min_length=2, max_length=120)
    owner_email: str = Field(min_length=3, max_length=255)
    owner_phone: str = Field(min_length=6, max_length=50)
    images: List[PropertyImageUploadRequest] = Field(default_factory=list)


class BuyerProfileUpdateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)


class SavedSearchCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=160)
    query_text: Optional[str] = Field(default=None, max_length=255)
    filters: Dict[str, Any] = Field(default_factory=dict)


class SavedSearchResponse(BaseModel):
    id: int
    title: str
    query_text: Optional[str] = None
    filters: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class BuyerEnquiryItem(BaseModel):
    id: int
    enquiry_type: str
    lead_status: str
    interested_property_id: Optional[int] = None
    interested_property_title: Optional[str] = None
    preferred_city: Optional[str] = None
    budget: Optional[str] = None
    notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class BuyerOverviewResponse(BaseModel):
    saved_count: int
    enquiries_count: int
    appointments_count: int
    submissions_count: int
    searches_count: int
    recent_saved: List[PropertyResponse] = Field(default_factory=list)
    recent_enquiries: List[BuyerEnquiryItem] = Field(default_factory=list)
    recent_appointments: List[AppointmentResponse] = Field(default_factory=list)
