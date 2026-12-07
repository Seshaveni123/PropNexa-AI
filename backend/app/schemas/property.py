from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field, model_validator

PropertyType = Literal[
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

ListingPurpose = Literal["buy", "rent"]

PropertyCategory = Literal["residential", "commercial", "plots_land"]

PropertyStatus = Literal[
    "Available",
    "Under Construction",
    "Sold",
    "Rented",
    "Inactive",
]

PossessionStatus = Literal[
    "Ready to Move",
    "Under Construction",
    "New Launch",
]


class PropertyImageResponse(BaseModel):
    id: int
    property_id: int
    agency_id: int
    image_url: str
    caption: Optional[str] = None
    is_primary: bool
    is_demo: bool
    mime_type: Optional[str] = None
    file_size_bytes: Optional[int] = None
    sort_order: int
    created_at: datetime

    model_config = {"from_attributes": True}


class PropertyImageUploadRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=160)
    mime_type: str = Field(min_length=3, max_length=64)
    content_base64: str = Field(min_length=1)
    caption: Optional[str] = Field(default=None, max_length=200)
    is_primary: bool = False


class PropertyMediaResponse(BaseModel):
    id: int
    property_id: int
    agency_id: int
    media_type: str
    title: str
    file_url: str
    mime_type: Optional[str] = None
    file_size_bytes: Optional[int] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PropertyMediaUploadRequest(BaseModel):
    media_type: Literal["video", "floor_plan", "brochure", "document"]
    title: str = Field(min_length=2, max_length=200)
    filename: str = Field(min_length=1, max_length=160)
    mime_type: str = Field(min_length=3, max_length=80)
    content_base64: str = Field(min_length=1)


class PropertyBase(BaseModel):
    property_title: str = Field(min_length=3, max_length=200)
    project_name: str = Field(min_length=2, max_length=160)
    developer_name: Optional[str] = Field(default=None, max_length=160)
    property_type: PropertyType
    listing_purpose: ListingPurpose = "buy"
    property_category: Optional[PropertyCategory] = None
    bhk: Optional[str] = Field(default=None, max_length=24)
    bathrooms: Optional[int] = Field(default=None, ge=0, le=50)
    built_up_area: Optional[float] = Field(default=None, gt=0, le=1000000)
    carpet_area: Optional[float] = Field(default=None, gt=0, le=1000000)
    price: float = Field(gt=0, le=100000000000)
    price_per_sqft: Optional[float] = Field(default=None, gt=0, le=1000000)
    city: str = Field(min_length=2, max_length=100)
    locality: str = Field(min_length=2, max_length=160)
    full_address: Optional[str] = Field(default=None, max_length=1000)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    description: Optional[str] = Field(default=None, max_length=5000)
    amenities: List[str] = Field(default_factory=list)
    furnishing_status: Optional[str] = Field(default=None, max_length=60)
    parking: Optional[str] = Field(default=None, max_length=60)
    floor_number: Optional[int] = Field(default=None, ge=0, le=200)
    total_floors: Optional[int] = Field(default=None, ge=0, le=200)
    possession_status: PossessionStatus = "Ready to Move"
    possession_date: Optional[str] = Field(default=None, max_length=40)
    rera_number: Optional[str] = Field(default=None, max_length=120)
    property_status: PropertyStatus = "Available"
    featured: bool = False
    is_published: bool = True
    is_demo: bool = False

    @model_validator(mode="after")
    def _validate_areas(self) -> "PropertyBase":
        if (
            self.built_up_area is not None
            and self.carpet_area is not None
            and self.carpet_area > self.built_up_area
        ):
            raise ValueError("Carpet area cannot exceed built-up area.")
        return self


class PropertyCreate(PropertyBase):
    pass


class PropertyUpdate(BaseModel):
    property_title: Optional[str] = Field(default=None, min_length=3, max_length=200)
    project_name: Optional[str] = Field(default=None, min_length=2, max_length=160)
    developer_name: Optional[str] = Field(default=None, max_length=160)
    property_type: Optional[PropertyType] = None
    listing_purpose: Optional[ListingPurpose] = None
    property_category: Optional[PropertyCategory] = None
    bhk: Optional[str] = Field(default=None, max_length=24)
    bathrooms: Optional[int] = Field(default=None, ge=0, le=50)
    built_up_area: Optional[float] = Field(default=None, gt=0, le=1000000)
    carpet_area: Optional[float] = Field(default=None, gt=0, le=1000000)
    price: Optional[float] = Field(default=None, gt=0, le=100000000000)
    price_per_sqft: Optional[float] = Field(default=None, gt=0, le=1000000)
    city: Optional[str] = Field(default=None, min_length=2, max_length=100)
    locality: Optional[str] = Field(default=None, min_length=2, max_length=160)
    full_address: Optional[str] = Field(default=None, max_length=1000)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    description: Optional[str] = Field(default=None, max_length=5000)
    amenities: Optional[List[str]] = None
    furnishing_status: Optional[str] = Field(default=None, max_length=60)
    parking: Optional[str] = Field(default=None, max_length=60)
    floor_number: Optional[int] = Field(default=None, ge=0, le=200)
    total_floors: Optional[int] = Field(default=None, ge=0, le=200)
    possession_status: Optional[PossessionStatus] = None
    possession_date: Optional[str] = Field(default=None, max_length=40)
    rera_number: Optional[str] = Field(default=None, max_length=120)
    property_status: Optional[PropertyStatus] = None
    featured: Optional[bool] = None
    is_published: Optional[bool] = None
    is_demo: Optional[bool] = None


class PropertyResponse(BaseModel):
    id: int
    agency_id: int
    property_title: str
    project_name: str
    developer_name: Optional[str] = None
    property_type: str
    listing_purpose: str = "buy"
    property_category: str = "residential"
    bhk: Optional[str] = None
    bathrooms: Optional[int] = None
    built_up_area: Optional[float] = None
    carpet_area: Optional[float] = None
    price: float
    price_per_sqft: Optional[float] = None
    city: str
    locality: str
    full_address: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    description: Optional[str] = None
    amenities: List[str]
    furnishing_status: Optional[str] = None
    parking: Optional[str] = None
    floor_number: Optional[int] = None
    total_floors: Optional[int] = None
    possession_status: str
    possession_date: Optional[str] = None
    rera_number: Optional[str] = None
    property_status: str
    approval_status: str = "approved"
    is_published: bool = True
    submission_source: str = "admin"
    owner_name: Optional[str] = None
    owner_email: Optional[str] = None
    owner_phone: Optional[str] = None
    featured: bool
    is_demo: bool
    images: List[PropertyImageResponse] = Field(default_factory=list)
    media_assets: List[PropertyMediaResponse] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class PropertyListResponse(BaseModel):
    items: List[PropertyResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class PropertySummaryResponse(BaseModel):
    total_properties: int
    available_properties: int
    under_construction_properties: int
    sold_properties: int
    demo_properties: int
    verified_properties: int
    published_properties: int = 0
    pending_approvals_count: int = 0


class PropertyMatchScore(BaseModel):
    property: PropertyResponse
    match_score: int
    compatibility_tier: str
    budget_score: int
    location_score: int
    property_type_score: int
    bhk_score: int
    area_score: int
    other_score: int
    matching_criteria: List[str]
    unmatched_criteria: List[str]
    missing_preferences: List[str]
    explanation: str
    disclaimer: str


class LeadPropertyMatchesResponse(BaseModel):
    lead_id: int
    lead_name: str
    buyer_preferences: dict
    total_evaluated: int
    matched_count: int
    matches: List[PropertyMatchScore]
    generated_at: datetime


class SimilarPropertiesResponse(BaseModel):
    property_id: int
    property_title: str
    count: int
    similar_properties: List[PropertyResponse]

