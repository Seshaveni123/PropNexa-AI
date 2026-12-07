from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.agents.orchestrator import SalesAgentOrchestrator
from app.api.routes import get_orchestrator
from app.database.session import get_db
from app.models.property import Property
from app.schemas.auth import UserResponse
from app.schemas.chat import ChatRequest, ChatResponse
from app.schemas.crm import AppointmentResponse
from app.schemas.marketplace import (
    OwnerPropertySubmissionRequest,
    PublicEnquiryRequest,
    PublicEnquiryResponse,
    PublicHomeResponse,
    PublicPropertyDetailResponse,
    PublicSiteVisitRequest,
)
from app.schemas.property import PropertyListResponse, PropertyResponse
from app.schemas.voice import (
    VoiceMessageRequest,
    VoiceMessageResponse,
    VoiceSessionCreate,
    VoiceSessionResponse,
)
from app.services import auth_service, marketplace_service, property_service, voice_service

public_router = APIRouter(prefix="/api/public", tags=["Public Marketplace"])


@public_router.get("/marketplace/home", response_model=PublicHomeResponse)
def get_public_home(db: Session = Depends(get_db)) -> PublicHomeResponse:
    return marketplace_service.get_public_home_data(db)


@public_router.get("/properties", response_model=PropertyListResponse)
def list_public_properties(
    q: Optional[str] = Query(default=None, max_length=160),
    search: Optional[str] = Query(default=None, max_length=160),
    city: Optional[str] = Query(default=None, max_length=100),
    locality: Optional[str] = Query(default=None, max_length=160),
    project: Optional[str] = Query(default=None, max_length=160),
    listing_purpose: Optional[str] = Query(default=None, max_length=20),
    property_category: Optional[str] = Query(default=None, max_length=40),
    property_type: Optional[str] = Query(default=None, max_length=60),
    bhk: Optional[str] = Query(default=None, max_length=24),
    min_price: Optional[float] = Query(default=None, ge=0),
    max_price: Optional[float] = Query(default=None, ge=0),
    min_area: Optional[float] = Query(default=None, ge=0),
    max_area: Optional[float] = Query(default=None, ge=0),
    furnishing_status: Optional[str] = Query(default=None, max_length=60),
    possession_status: Optional[str] = Query(default=None, max_length=60),
    property_status: Optional[str] = Query(default=None, max_length=40),
    amenities: Optional[str] = Query(default=None, max_length=300),
    featured: Optional[bool] = Query(default=None),
    sort_by: str = Query(
        default="created_at",
        pattern="^(created_at|price|area|built_up_area|relevance)$",
    ),
    sort_order: str = Query(default="desc", pattern="^(asc|desc)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: Session = Depends(get_db),
) -> PropertyListResponse:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="min_price cannot be greater than max_price.",
        )
    return marketplace_service.list_public_properties(
        db=db,
        query_str=q or search,
        city=city,
        locality=locality,
        project=project,
        listing_purpose=listing_purpose,
        property_category=property_category,
        property_type=property_type,
        bhk=bhk,
        min_price=min_price,
        max_price=max_price,
        min_area=min_area,
        max_area=max_area,
        furnishing_status=furnishing_status,
        possession_status=possession_status,
        property_status=property_status,
        amenities=amenities,
        featured=featured,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


@public_router.get("/properties/{property_id}", response_model=PublicPropertyDetailResponse)
def get_public_property_detail(
    property_id: int,
    db: Session = Depends(get_db),
) -> PublicPropertyDetailResponse:
    return marketplace_service.get_public_property_detail(db, property_id)


@public_router.get("/properties/media/{agency_id}/{property_id}/{filename}")
def get_public_property_image(
    agency_id: int,
    property_id: int,
    filename: str,
    db: Session = Depends(get_db),
):
    prop = (
        db.query(Property)
        .filter(
            Property.id == property_id,
            Property.agency_id == agency_id,
            Property.approval_status == "approved",
            Property.is_published == True,
        )
        .first()
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found.")
    base_dir = property_service.PROPERTY_IMAGES_DIR.resolve()
    target = (base_dir / str(agency_id) / str(property_id) / filename).resolve()
    if base_dir not in target.parents or not target.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Image not found.")
    return FileResponse(target)


@public_router.post(
    "/enquiries",
    response_model=PublicEnquiryResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_public_enquiry(
    payload: PublicEnquiryRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.get_current_user),
) -> PublicEnquiryResponse:
    return marketplace_service.submit_public_enquiry(db, payload, buyer_user=current_user)


@public_router.post(
    "/site-visits",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_public_site_visit(
    payload: PublicSiteVisitRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.get_current_user),
) -> AppointmentResponse:
    return marketplace_service.schedule_public_site_visit(db, payload, buyer_user=current_user)


@public_router.post(
    "/property-submissions",
    response_model=PropertyResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_owner_property(
    payload: OwnerPropertySubmissionRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.get_current_user),
) -> PropertyResponse:
    return marketplace_service.submit_owner_property(db, payload, buyer_user=current_user)


@public_router.post("/ai/chat", response_model=ChatResponse)
def public_ai_chat(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: Optional[UserResponse] = Depends(auth_service.get_current_user_optional),
    orchestrator: SalesAgentOrchestrator = Depends(get_orchestrator),
) -> ChatResponse:
    agency = auth_service.get_primary_agency(db)
    role_scope = "buyer" if (current_user and current_user.role == "buyer") else "public"
    user_id = current_user.id if (current_user and current_user.role == "buyer") else None
    return orchestrator.handle_turn(
        db=db,
        session_id=payload.session_id,
        user_message=payload.message.strip(),
        channel="text",
        agency_id=agency.id,
        agency_name=agency.agency_name,
        user_role=role_scope,
        user_id=user_id,
    )


@public_router.post(
    "/voice/sessions",
    response_model=VoiceSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_public_voice_session(
    payload: Optional[VoiceSessionCreate] = None,
    db: Session = Depends(get_db),
) -> VoiceSessionResponse:
    agency = auth_service.get_primary_agency(db)
    p = payload or VoiceSessionCreate()
    return voice_service.create_or_init_voice_session(
        db,
        agency_id=agency.id,
        session_id=p.session_id,
        lead_id=p.lead_id,
        metadata=p.metadata,
    )


@public_router.post("/voice/sessions/{session_id}/messages", response_model=VoiceMessageResponse)
def send_public_voice_message(
    session_id: str,
    payload: VoiceMessageRequest,
    db: Session = Depends(get_db),
    current_user: Optional[UserResponse] = Depends(auth_service.get_current_user_optional),
    orchestrator: SalesAgentOrchestrator = Depends(get_orchestrator),
) -> VoiceMessageResponse:
    agency = auth_service.get_primary_agency(db)
    sess = voice_service.get_voice_session(db, agency_id=agency.id, session_id=session_id)
    if not sess:
        voice_service.create_or_init_voice_session(db, agency_id=agency.id, session_id=session_id)

    role_scope = "buyer" if (current_user and current_user.role == "buyer") else "public"
    user_id = current_user.id if (current_user and current_user.role == "buyer") else None
    chat_resp = orchestrator.handle_turn(
        db=db,
        session_id=session_id,
        user_message=payload.message.strip(),
        channel="voice",
        agency_id=agency.id,
        agency_name=agency.agency_name,
        user_role=role_scope,
        user_id=user_id,
    )
    updated_sess = voice_service.get_voice_session(db, agency_id=agency.id, session_id=session_id)
    return VoiceMessageResponse(
        session_id=session_id,
        reply=chat_resp.reply,
        tools_used=chat_resp.tools_used,
        retrieved_sources=chat_resp.retrieved_sources,
        embedded_properties=[
            p.model_dump() if hasattr(p, "model_dump") else p
            for p in (chat_resp.embedded_properties or [])
        ],
        lead_context=chat_resp.lead_context,
        duration_seconds=updated_sess.duration_seconds if updated_sess else 0,
        handoff_suggested=any(
            k in payload.message.lower()
            for k in ("human", "agent", "representative", "manager", "call me", "person")
        ),
    )
