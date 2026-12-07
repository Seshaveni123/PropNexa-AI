import json
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.entities import Appointment, Notification
from app.models.integration import IntegrationConnection
from app.models.knowledge import KnowledgeDocument
from app.models.lead import Lead
from app.models.marketplace import SavedProperty, SavedSearch
from app.models.property import Property
from app.models.user import User
from app.schemas.auth import UserResponse
from app.schemas.crm import AppointmentResponse
from app.schemas.lead import LeadCreate
from app.schemas.marketplace import (
    BuyerEnquiryItem,
    BuyerOverviewResponse,
    OwnerPropertySubmissionRequest,
    PublicAgencyContact,
    PublicCityStat,
    PublicEnquiryRequest,
    PublicEnquiryResponse,
    PublicHomeResponse,
    PublicPropertyDetailResponse,
    PublicPropertyDocument,
    PublicSiteVisitRequest,
    SavedSearchCreateRequest,
    SavedSearchResponse,
)
from app.schemas.property import PropertyListResponse, PropertyResponse
from app.services import (
    appointment_service,
    auth_service,
    lead_service,
    matching_service,
    property_service,
)
from app.services.appointment_service import (
    AppointmentConflictError,
    AppointmentValidationError,
)


def _public_property_query(db: Session, agency_id: int):
    return (
        db.query(Property)
        .options(joinedload(Property.images), joinedload(Property.media_assets))
        .filter(
            Property.agency_id == agency_id,
            Property.approval_status == "approved",
            Property.is_published == True,
            Property.property_status != "Inactive",
        )
    )


def get_public_agency_contact(db: Session) -> tuple[int, PublicAgencyContact]:
    agency = auth_service.get_primary_agency(db)
    wa_conn = (
        db.query(IntegrationConnection)
        .filter(
            IntegrationConnection.agency_id == agency.id,
            IntegrationConnection.provider == "whatsapp",
            IntegrationConnection.status == "connected",
        )
        .first()
    )
    wa_phone: Optional[str] = None
    if wa_conn and wa_conn.config_json:
        try:
            cfg = json.loads(wa_conn.config_json)
            wa_phone = cfg.get("business_phone")
        except Exception:
            wa_phone = None

    contact = PublicAgencyContact(
        agency_name=agency.agency_name,
        phone=agency.phone or wa_phone,
        email=agency.email,
        city=agency.city,
        whatsapp_number=wa_phone,
        whatsapp_configured=bool(wa_conn and wa_phone),
    )
    return agency.id, contact


def get_public_home_data(db: Session) -> PublicHomeResponse:
    agency_id, contact = get_public_agency_contact(db)

    featured_rows = (
        _public_property_query(db, agency_id)
        .filter(Property.featured == True)
        .order_by(Property.created_at.desc())
        .limit(8)
        .all()
    )
    newly_added_rows = (
        _public_property_query(db, agency_id)
        .order_by(Property.created_at.desc(), Property.id.desc())
        .limit(8)
        .all()
    )
    if not featured_rows:
        featured_rows = newly_added_rows[:6]

    new_projects_rows = (
        _public_property_query(db, agency_id)
        .filter(Property.possession_status.in_(["New Launch", "Under Construction"]))
        .order_by(Property.created_at.desc())
        .limit(8)
        .all()
    )
    recently_updated_rows = (
        _public_property_query(db, agency_id)
        .order_by(Property.updated_at.desc(), Property.id.desc())
        .limit(8)
        .all()
    )

    city_counts = (
        db.query(Property.city, func.count(Property.id))
        .filter(
            Property.agency_id == agency_id,
            Property.approval_status == "approved",
            Property.is_published == True,
            Property.property_status != "Inactive",
        )
        .group_by(Property.city)
        .order_by(func.count(Property.id).desc(), Property.city.asc())
        .all()
    )

    return PublicHomeResponse(
        agency=contact,
        featured_properties=[property_service._to_property_response(p) for p in featured_rows],
        newly_added=[property_service._to_property_response(p) for p in newly_added_rows],
        new_projects=[property_service._to_property_response(p) for p in new_projects_rows],
        recently_updated=[property_service._to_property_response(p) for p in recently_updated_rows],
        cities=[PublicCityStat(city=c, property_count=int(cnt)) for c, cnt in city_counts if c],
    )


def list_public_properties(
    db: Session,
    query_str: Optional[str] = None,
    city: Optional[str] = None,
    locality: Optional[str] = None,
    project: Optional[str] = None,
    listing_purpose: Optional[str] = None,
    property_category: Optional[str] = None,
    property_type: Optional[str] = None,
    bhk: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_area: Optional[float] = None,
    max_area: Optional[float] = None,
    furnishing_status: Optional[str] = None,
    possession_status: Optional[str] = None,
    property_status: Optional[str] = None,
    amenities: Optional[str] = None,
    featured: Optional[bool] = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 12,
) -> PropertyListResponse:
    agency_id, _ = get_public_agency_contact(db)
    return matching_service.search_properties_advanced(
        db=db,
        agency_id=agency_id,
        query_str=query_str,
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
        only_public=True,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )


def get_public_property_detail(
    db: Session, property_id: int
) -> PublicPropertyDetailResponse:
    agency_id, contact = get_public_agency_contact(db)
    prop = (
        _public_property_query(db, agency_id)
        .filter(Property.id == property_id)
        .first()
    )
    if prop is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property not found or unavailable.",
        )

    sims = matching_service.find_similar_properties(
        db=db, agency_id=agency_id, property_id=property_id, limit=4, only_public=True
    )

    docs = (
        db.query(KnowledgeDocument)
        .filter(
            KnowledgeDocument.agency_id == agency_id,
            KnowledgeDocument.property_id == property_id,
        )
        .order_by(KnowledgeDocument.created_at.desc())
        .all()
    )

    return PublicPropertyDetailResponse(
        property=property_service._to_property_response(prop),
        similar_properties=sims.similar_properties,
        documents=[
            PublicPropertyDocument(
                id=d.id,
                title=d.title,
                category=d.category,
                filename=d.filename,
                file_type=d.file_type,
                updated_at=d.updated_at,
            )
            for d in docs
        ],
        agency=contact,
    )


def _create_or_link_public_lead(
    db: Session,
    agency_id: int,
    full_name: str,
    phone_number: str,
    email: Optional[str],
    property_obj: Optional[Property],
    enquiry_type: str,
    notes: Optional[str],
    budget_max: Optional[float],
    preferred_city: Optional[str],
    buyer_user: Optional[UserResponse],
) -> Lead:
    clean_email = email.strip().lower() if email and email.strip() else (
        buyer_user.email if buyer_user else None
    )
    existing: Optional[Lead] = None
    if buyer_user:
        existing = (
            db.query(Lead)
            .filter(
                Lead.agency_id == agency_id,
                Lead.buyer_user_id == buyer_user.id,
                Lead.interested_property_id == (property_obj.id if property_obj else None),
            )
            .first()
        )
    if existing is not None:
        if notes:
            existing.notes = f"{existing.notes}\n{notes}".strip() if existing.notes else notes
        existing.enquiry_type = enquiry_type
        db.commit()
        db.refresh(existing)
        return existing

    lead_payload = LeadCreate(
        full_name=full_name.strip(),
        email=clean_email,
        phone_number=phone_number.strip(),
        whatsapp_number=phone_number.strip(),
        budget_max=budget_max or (float(property_obj.price) if property_obj else None),
        preferred_city=preferred_city or (property_obj.city if property_obj else None),
        preferred_locality=property_obj.locality if property_obj else None,
        preferred_property_type=property_obj.property_type if property_obj else None,
        preferred_bhk=property_obj.bhk if property_obj else None,
        purpose=property_obj.listing_purpose if property_obj else "buy",
        lead_source="website",
        lead_status="new",
        lead_temperature="hot" if enquiry_type in ("site_visit", "callback") else "warm",
        notes=notes,
    )
    created = lead_service.create_lead(
        db=db,
        agency_id=agency_id,
        payload=lead_payload,
        current_user_id=None,
    )
    lead = db.query(Lead).filter(Lead.id == created.id).first()
    assert lead is not None
    lead.buyer_user_id = buyer_user.id if buyer_user else None
    lead.interested_property_id = property_obj.id if property_obj else None
    lead.enquiry_type = enquiry_type
    if property_obj:
        lead.product_interest = property_obj.property_title
    db.commit()
    db.refresh(lead)
    return lead


def submit_public_enquiry(
    db: Session,
    payload: PublicEnquiryRequest,
    buyer_user: Optional[UserResponse] = None,
) -> PublicEnquiryResponse:
    agency_id, _ = get_public_agency_contact(db)
    prop: Optional[Property] = None
    if payload.property_id is not None:
        prop = (
            _public_property_query(db, agency_id)
            .filter(Property.id == payload.property_id)
            .first()
        )
        if prop is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referenced property not found or unavailable.",
            )

    note_parts = []
    if prop:
        note_parts.append(f"Property: {prop.property_title} (#{prop.id})")
    if payload.message and payload.message.strip():
        note_parts.append(payload.message.strip())

    lead = _create_or_link_public_lead(
        db=db,
        agency_id=agency_id,
        full_name=payload.full_name,
        phone_number=payload.phone_number,
        email=payload.email,
        property_obj=prop,
        enquiry_type=payload.enquiry_type,
        notes=" | ".join(note_parts) if note_parts else None,
        budget_max=payload.budget_max,
        preferred_city=payload.preferred_city,
        buyer_user=buyer_user,
    )

    label = {
        "enquiry": "Property Enquiry",
        "callback": "Callback Request",
        "contact": "Website Contact Message",
    }.get(payload.enquiry_type, "Website Enquiry")

    lead_service.record_activity(
        db=db,
        agency_id=agency_id,
        lead_id=lead.id,
        activity_type=f"public_{payload.enquiry_type}",
        title=f"{label} from {payload.full_name.strip()}",
        description=" | ".join(note_parts) if note_parts else "Submitted via PropNexa public marketplace.",
        details={"property_id": prop.id if prop else None, "enquiry_type": payload.enquiry_type},
    )

    # Notify agency admin team
    admins = (
        db.query(User)
        .filter(User.agency_id == agency_id, User.role.in_(["admin", "sales_manager"]))
        .all()
    )
    for adm in admins:
        db.add(
            Notification(
                agency_id=agency_id,
                user_id=adm.id,
                title=f"New {label}: {payload.full_name.strip()}",
                message=(
                    f"{prop.property_title} — {payload.phone_number.strip()}"
                    if prop
                    else payload.phone_number.strip()
                ),
                category="lead",
                priority="high",
                link_url=f"/admin/lead-details/{lead.id}",
            )
        )
    db.commit()

    return PublicEnquiryResponse(
        success=True,
        lead_id=lead.id,
        enquiry_type=payload.enquiry_type,
        message=f"Thank you! Your {label.lower()} has been sent to our advisory team.",
    )


def schedule_public_site_visit(
    db: Session,
    payload: PublicSiteVisitRequest,
    buyer_user: Optional[UserResponse] = None,
) -> AppointmentResponse:
    agency_id, _ = get_public_agency_contact(db)
    prop: Optional[Property] = None
    if payload.property_id is not None:
        prop = (
            _public_property_query(db, agency_id)
            .filter(Property.id == payload.property_id)
            .first()
        )
        if prop is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Referenced property not found or unavailable.",
            )

    lead = _create_or_link_public_lead(
        db=db,
        agency_id=agency_id,
        full_name=payload.full_name,
        phone_number=payload.phone_number,
        email=payload.email,
        property_obj=prop,
        enquiry_type="site_visit",
        notes=payload.notes,
        budget_max=None,
        preferred_city=None,
        buyer_user=buyer_user,
    )

    try:
        appt_resp = appointment_service.book_appointment(
            db=db,
            lead_id=lead.id,
            scheduled_date=payload.scheduled_date,
            scheduled_time=payload.scheduled_time,
            property_id=prop.id if prop else None,
            appointment_type="site_visit",
            location=f"{prop.project_name}, {prop.locality}, {prop.city}" if prop else None,
            topic=f"Site Visit: {prop.property_title}" if prop else "Property Site Visit",
            notes=payload.notes,
            agency_id=agency_id,
            status="Pending",
        )
    except AppointmentConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    except AppointmentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    if buyer_user:
        appt = db.query(Appointment).filter(Appointment.id == appt_resp.id).first()
        if appt:
            appt.buyer_user_id = buyer_user.id
            db.commit()

    admins = (
        db.query(User)
        .filter(User.agency_id == agency_id, User.role.in_(["admin", "sales_manager"]))
        .all()
    )
    for adm in admins:
        db.add(
            Notification(
                agency_id=agency_id,
                user_id=adm.id,
                title=f"Pending Booking Request: {payload.full_name.strip()}",
                message=f"{payload.scheduled_date} at {payload.scheduled_time}",
                category="appointment",
                priority="high",
                link_url="/admin/bookings",
            )
        )
    db.commit()

    return appt_resp


def submit_owner_property(
    db: Session,
    payload: OwnerPropertySubmissionRequest,
    buyer_user: Optional[UserResponse] = None,
) -> PropertyResponse:
    agency_id, _ = get_public_agency_contact(db)

    if (
        payload.built_up_area is not None
        and payload.carpet_area is not None
        and payload.carpet_area > payload.built_up_area
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Carpet area cannot exceed built-up area.",
        )

    price_per_sqft = (
        round(payload.price / payload.built_up_area, 2)
        if payload.built_up_area
        else None
    )

    prop = Property(
        agency_id=agency_id,
        property_title=payload.property_title.strip(),
        project_name=(payload.project_name or payload.property_title).strip(),
        property_type=payload.property_type,
        listing_purpose=payload.listing_purpose,
        property_category=property_service.infer_property_category(payload.property_type),
        bhk=payload.bhk.strip() if payload.bhk else None,
        bathrooms=payload.bathrooms,
        built_up_area=payload.built_up_area,
        carpet_area=payload.carpet_area,
        price=payload.price,
        price_per_sqft=price_per_sqft,
        city=payload.city.strip(),
        locality=payload.locality.strip(),
        full_address=payload.full_address.strip() if payload.full_address else None,
        description=payload.description.strip() if payload.description else None,
        amenities=json.dumps([a.strip() for a in payload.amenities if a.strip()]),
        furnishing_status=payload.furnishing_status,
        parking=payload.parking,
        possession_status=payload.possession_status,
        rera_number=payload.rera_number.strip() if payload.rera_number else None,
        property_status="Available",
        approval_status="pending",
        is_published=False,
        submission_source="owner_submission",
        submitted_by_user_id=buyer_user.id if buyer_user else None,
        owner_name=payload.owner_name.strip(),
        owner_email=payload.owner_email.strip().lower(),
        owner_phone=payload.owner_phone.strip(),
        featured=False,
        is_demo=False,
    )
    db.add(prop)
    db.flush()

    for idx, img_req in enumerate(payload.images[:8]):
        img_req.is_primary = img_req.is_primary or idx == 0
        property_service.add_property_image(db, agency_id, prop.id, img_req)

    # Also record submission inside Admin CRM Lead & Activity timeline
    crm_enquiry_type = "property_rent" if prop.listing_purpose == "rent" else "property_sale"
    purpose_label = "Rent" if prop.listing_purpose == "rent" else "Sale"
    crm_lead = _create_or_link_public_lead(
        db=db,
        agency_id=agency_id,
        full_name=payload.owner_name,
        phone_number=payload.owner_phone,
        email=payload.owner_email,
        property_obj=prop,
        enquiry_type=crm_enquiry_type,
        notes=f"Owner submitted property for {purpose_label}: {prop.property_title} ({prop.locality}, {prop.city}) — Expected ₹{prop.price:,.0f}",
        budget_max=float(prop.price),
        preferred_city=prop.city,
        buyer_user=buyer_user,
    )
    lead_service.record_activity(
        db=db,
        agency_id=agency_id,
        lead_id=crm_lead.id,
        activity_type=f"owner_{crm_enquiry_type}",
        title=f"Owner Property Submission ({purpose_label}): {prop.property_title}",
        description=f"Pending Admin Review in Property Approvals. Location: {prop.locality}, {prop.city}.",
        details={"property_id": prop.id, "listing_purpose": prop.listing_purpose},
    )

    admins = (
        db.query(User)
        .filter(User.agency_id == agency_id, User.role.in_(["admin", "sales_manager"]))
        .all()
    )
    for adm in admins:
        db.add(
            Notification(
                agency_id=agency_id,
                user_id=adm.id,
                title=f"Pending Property Approval ({purpose_label}): {prop.property_title}",
                message=f"Submitted by {prop.owner_name} ({prop.city}). Review before publishing.",
                category="property",
                priority="high",
                link_url="/admin/approvals",
            )
        )
    db.commit()
    db.refresh(prop)
    return property_service._to_property_response(prop)


# --- Buyer Dashboard Services (strictly scoped to current buyer_user.id) ---

def _build_buyer_enquiries(db: Session, buyer_user: UserResponse) -> List[BuyerEnquiryItem]:
    leads = (
        db.query(Lead)
        .filter(Lead.buyer_user_id == buyer_user.id)
        .order_by(Lead.created_at.desc())
        .all()
    )
    prop_ids = [l.interested_property_id for l in leads if l.interested_property_id]
    prop_titles: Dict[int, str] = {}
    if prop_ids:
        for pid, title in db.query(Property.id, Property.property_title).filter(Property.id.in_(prop_ids)).all():
            prop_titles[pid] = title

    return [
        BuyerEnquiryItem(
            id=l.id,
            enquiry_type=getattr(l, "enquiry_type", "general") or "general",
            lead_status=l.lead_status,
            interested_property_id=l.interested_property_id,
            interested_property_title=prop_titles.get(l.interested_property_id or -1),
            preferred_city=l.preferred_city,
            budget=l.budget,
            notes=l.notes,
            created_at=l.created_at,
            updated_at=l.updated_at,
        )
        for l in leads
    ]


def get_buyer_overview(db: Session, buyer_user: UserResponse) -> BuyerOverviewResponse:
    saved_props = list_saved_properties(db, buyer_user)
    enquiries = _build_buyer_enquiries(db, buyer_user)
    appointments = list_buyer_appointments(db, buyer_user)
    submissions = list_buyer_submissions(db, buyer_user)
    searches = list_saved_searches(db, buyer_user)
    return BuyerOverviewResponse(
        saved_count=len(saved_props),
        enquiries_count=len(enquiries),
        appointments_count=len(appointments),
        submissions_count=len(submissions),
        searches_count=len(searches),
        recent_saved=saved_props[:4],
        recent_enquiries=enquiries[:5],
        recent_appointments=appointments[:5],
    )


def update_buyer_profile(
    db: Session, buyer_user: UserResponse, name: str
) -> UserResponse:
    user = db.query(User).filter(User.id == buyer_user.id).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Buyer not found.")
    user.name = name.strip()
    db.commit()
    db.refresh(user)
    return auth_service._to_user_response(user, buyer_user.agency_name)


def list_saved_properties(db: Session, buyer_user: UserResponse) -> List[PropertyResponse]:
    rows = (
        db.query(SavedProperty)
        .join(Property, SavedProperty.property_id == Property.id)
        .filter(
            SavedProperty.user_id == buyer_user.id,
            Property.approval_status == "approved",
            Property.is_published == True,
        )
        .order_by(SavedProperty.created_at.desc())
        .all()
    )
    return [property_service._to_property_response(r.property) for r in rows]


def save_property(db: Session, buyer_user: UserResponse, property_id: int) -> dict:
    agency_id, _ = get_public_agency_contact(db)
    prop = (
        _public_property_query(db, agency_id)
        .filter(Property.id == property_id)
        .first()
    )
    if prop is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Property not found.")
    existing = (
        db.query(SavedProperty)
        .filter(SavedProperty.user_id == buyer_user.id, SavedProperty.property_id == property_id)
        .first()
    )
    if existing is None:
        db.add(SavedProperty(user_id=buyer_user.id, property_id=property_id))
        db.commit()
    return {"saved": True, "property_id": property_id}


def unsave_property(db: Session, buyer_user: UserResponse, property_id: int) -> dict:
    row = (
        db.query(SavedProperty)
        .filter(SavedProperty.user_id == buyer_user.id, SavedProperty.property_id == property_id)
        .first()
    )
    if row:
        db.delete(row)
        db.commit()
    return {"saved": False, "property_id": property_id}


def list_buyer_enquiries(db: Session, buyer_user: UserResponse) -> List[BuyerEnquiryItem]:
    return _build_buyer_enquiries(db, buyer_user)


def list_buyer_appointments(db: Session, buyer_user: UserResponse) -> List[AppointmentResponse]:
    appts = (
        db.query(Appointment)
        .join(Lead, Appointment.lead_id == Lead.id)
        .filter(
            (Appointment.buyer_user_id == buyer_user.id)
            | (Lead.buyer_user_id == buyer_user.id)
        )
        .order_by(Appointment.scheduled_date.desc(), Appointment.scheduled_time.desc())
        .all()
    )
    return [appointment_service._to_response(a, db) for a in appts]


def list_saved_searches(db: Session, buyer_user: UserResponse) -> List[SavedSearchResponse]:
    rows = (
        db.query(SavedSearch)
        .filter(SavedSearch.user_id == buyer_user.id)
        .order_by(SavedSearch.created_at.desc())
        .all()
    )
    out: List[SavedSearchResponse] = []
    for r in rows:
        try:
            filters = json.loads(r.filters_json or "{}")
            if not isinstance(filters, dict):
                filters = {}
        except Exception:
            filters = {}
        out.append(
            SavedSearchResponse(
                id=r.id,
                title=r.title,
                query_text=r.query_text,
                filters=filters,
                created_at=r.created_at,
            )
        )
    return out


def create_saved_search(
    db: Session, buyer_user: UserResponse, payload: SavedSearchCreateRequest
) -> SavedSearchResponse:
    row = SavedSearch(
        user_id=buyer_user.id,
        title=payload.title.strip(),
        query_text=payload.query_text.strip() if payload.query_text else None,
        filters_json=json.dumps(payload.filters or {}),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return SavedSearchResponse(
        id=row.id,
        title=row.title,
        query_text=row.query_text,
        filters=payload.filters or {},
        created_at=row.created_at,
    )


def delete_saved_search(db: Session, buyer_user: UserResponse, search_id: int) -> dict:
    row = (
        db.query(SavedSearch)
        .filter(SavedSearch.id == search_id, SavedSearch.user_id == buyer_user.id)
        .first()
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Saved search not found.")
    db.delete(row)
    db.commit()
    return {"deleted": True, "id": search_id}


def list_buyer_submissions(db: Session, buyer_user: UserResponse) -> List[PropertyResponse]:
    rows = (
        db.query(Property)
        .options(joinedload(Property.images), joinedload(Property.media_assets))
        .filter(Property.submitted_by_user_id == buyer_user.id)
        .order_by(Property.created_at.desc())
        .all()
    )
    return [property_service._to_property_response(p) for p in rows]
