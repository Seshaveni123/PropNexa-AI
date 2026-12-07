import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple, Union

from fastapi import HTTPException, status
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session, joinedload

from app.models.entities import Appointment, CallSummary
from app.models.lead import Lead, LeadActivity
from app.models.user import User
from app.schemas.lead import (
    LeadActivityCreate,
    LeadActivityResponse,
    LeadCreate,
    LeadDetailsResponse,
    LeadListResponse,
    LeadResponse,
    LeadSummaryResponse,
    LeadUpdate,
)
from app.services.qualification_service import score_lead_profile


def _safe_json_list(raw: Optional[str]) -> List[Any]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


def _format_inr_crores_lakhs(amount: Optional[float]) -> Optional[str]:
    if amount is None:
        return None
    if amount >= 10_000_000:
        cr = amount / 10_000_000
        return f"₹{cr:.2f} Cr" if cr % 1 != 0 else f"₹{int(cr)} Cr"
    if amount >= 100_000:
        lakh = amount / 100_000
        return f"₹{lakh:.1f} L" if lakh % 1 != 0 else f"₹{int(lakh)} L"
    return f"₹{amount:,.0f}"


def format_budget_range(min_val: Optional[float], max_val: Optional[float]) -> Optional[str]:
    if min_val and max_val:
        return f"{_format_inr_crores_lakhs(min_val)} - {_format_inr_crores_lakhs(max_val)}"
    if max_val:
        return f"Up to {_format_inr_crores_lakhs(max_val)}"
    if min_val:
        return f"From {_format_inr_crores_lakhs(min_val)}"
    return None


def activity_to_response(act: LeadActivity) -> LeadActivityResponse:
    details_dict: Dict[str, Any] = {}
    if act.details_json:
        try:
            details_dict = json.loads(act.details_json)
        except json.JSONDecodeError:
            details_dict = {}

    return LeadActivityResponse(
        id=act.id,
        agency_id=act.agency_id,
        lead_id=act.lead_id,
        user_id=act.user_id,
        user_name=act.user.name if act.user else None,
        activity_type=act.activity_type,
        title=act.title,
        description=act.description,
        details=details_dict,
        created_at=act.created_at,
    )


def lead_to_response(lead: Lead) -> LeadResponse:
    display_full_name = lead.full_name or lead.name or f"Lead #{lead.id}"
    display_phone = lead.phone_number or lead.phone
    display_budget = lead.budget or format_budget_range(lead.budget_min, lead.budget_max)

    rep_name = lead.assigned_rep.name if lead.assigned_rep else None
    rep_email = lead.assigned_rep.email if lead.assigned_rep else None

    activity_count = len(lead.activities) if hasattr(lead, "activities") and lead.activities is not None else 0

    return LeadResponse(
        id=lead.id,
        agency_id=lead.agency_id,
        full_name=display_full_name,
        name=display_full_name,
        email=lead.email,
        phone_number=display_phone,
        phone=display_phone,
        whatsapp_number=lead.whatsapp_number,
        budget_min=lead.budget_min,
        budget_max=lead.budget_max,
        budget=display_budget,
        preferred_city=lead.preferred_city,
        preferred_locality=lead.preferred_locality,
        preferred_property_type=lead.preferred_property_type,
        preferred_bhk=lead.preferred_bhk,
        preferred_area_min=lead.preferred_area_min,
        preferred_area_max=lead.preferred_area_max,
        purpose=lead.purpose or "buy",
        lead_source=lead.lead_source or "website",
        lead_status=lead.lead_status or "new",
        lead_temperature=lead.lead_temperature or "warm",
        assigned_rep_id=lead.assigned_rep_id,
        assigned_rep_name=rep_name,
        assigned_rep_email=rep_email,
        notes=lead.notes,
        is_demo=bool(lead.is_demo),
        company=lead.company,
        company_size=lead.company_size,
        product_interest=lead.product_interest,
        requirements=lead.requirements,
        timeline=lead.timeline,
        lead_score=lead.lead_score or 0,
        lead_category=lead.lead_category or (lead.lead_temperature.upper() if lead.lead_temperature else "UNQUALIFIED"),
        sentiment=lead.sentiment,
        urgency=lead.urgency,
        objections=_safe_json_list(lead.objections_json),
        deal_value=lead.deal_value,
        converted_at=lead.converted_at,
        whatsapp_opt_in=bool(getattr(lead, "whatsapp_opt_in", True)),
        email_opt_in=bool(getattr(lead, "email_opt_in", True)),
        opted_out=bool(getattr(lead, "opted_out", False)),
        opted_out_reason=getattr(lead, "opted_out_reason", None),
        last_inbound_whatsapp_at=getattr(lead, "last_inbound_whatsapp_at", None),
        activity_count=activity_count,
        created_at=lead.created_at,
        updated_at=lead.updated_at,
    )


def record_activity(
    db: Session,
    agency_id: int,
    lead_id: int,
    activity_type: str,
    title: str,
    description: Optional[str] = None,
    user_id: Optional[int] = None,
    details: Optional[Dict[str, Any]] = None,
) -> LeadActivity:
    act = LeadActivity(
        agency_id=agency_id,
        lead_id=lead_id,
        user_id=user_id,
        activity_type=activity_type,
        title=title,
        description=description,
        details_json=json.dumps(details or {}),
        created_at=datetime.now(timezone.utc),
    )
    db.add(act)
    return act


def create_lead(
    db: Session,
    agency_id: int,
    payload: LeadCreate,
    current_user_id: Optional[int] = None,
) -> LeadResponse:
    # Validate assigned rep belongs to the same agency
    if payload.assigned_rep_id:
        rep = (
            db.query(User)
            .filter(User.id == payload.assigned_rep_id, User.agency_id == agency_id)
            .first()
        )
        if not rep:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Assigned sales representative #{payload.assigned_rep_id} does not belong to your agency.",
            )

    full_name = payload.full_name or payload.name or "Unnamed Prospect"
    phone_val = payload.phone_number or payload.phone

    # Budget range formatting
    budget_display = payload.budget or format_budget_range(payload.budget_min, payload.budget_max)

    # Lead qualification scoring
    qual = score_lead_profile(
        {
            "name": full_name,
            "email": payload.email,
            "company": payload.company,
            "company_size": payload.company_size,
            "product_interest": payload.product_interest,
            "budget": budget_display or payload.budget,
            "requirements": payload.requirements,
            "timeline": payload.timeline,
        }
    )

    temp = payload.lead_temperature
    if not temp:
        if qual.lead_category == "HOT":
            temp = "hot"
        elif qual.lead_category == "COLD":
            temp = "cold"
        else:
            temp = "warm"

    lead = Lead(
        agency_id=agency_id,
        full_name=full_name,
        name=full_name,
        email=payload.email,
        phone_number=phone_val,
        phone=phone_val,
        whatsapp_number=payload.whatsapp_number,
        budget_min=payload.budget_min,
        budget_max=payload.budget_max,
        budget=budget_display,
        preferred_city=payload.preferred_city,
        preferred_locality=payload.preferred_locality,
        preferred_property_type=payload.preferred_property_type,
        preferred_bhk=payload.preferred_bhk,
        preferred_area_min=payload.preferred_area_min,
        preferred_area_max=payload.preferred_area_max,
        purpose=payload.purpose or "buy",
        lead_source=payload.lead_source or "website",
        lead_status=payload.lead_status or "new",
        lead_temperature=temp,
        assigned_rep_id=payload.assigned_rep_id,
        notes=payload.notes,
        is_demo=payload.is_demo,
        deal_value=payload.deal_value,
        converted_at=datetime.now(timezone.utc) if (payload.lead_status or "").lower() == "converted" else None,
        whatsapp_opt_in=payload.whatsapp_opt_in,
        email_opt_in=payload.email_opt_in,
        opted_out=payload.opted_out,
        company=payload.company,
        company_size=payload.company_size,
        product_interest=payload.product_interest,
        requirements=payload.requirements,
        timeline=payload.timeline,
        lead_score=qual.lead_score,
        lead_category=qual.lead_category,
        urgency=qual.urgency,
        created_at=datetime.now(timezone.utc),
        updated_at=datetime.now(timezone.utc),
    )
    db.add(lead)
    db.flush()

    # Record creation activity
    record_activity(
        db=db,
        agency_id=agency_id,
        lead_id=lead.id,
        activity_type="lead_created",
        title=f"Lead created: {full_name}",
        description=f"Source: {lead.lead_source} · Status: {lead.lead_status} · Temperature: {lead.lead_temperature}",
        user_id=current_user_id,
        details={
            "source": lead.lead_source,
            "city": lead.preferred_city,
            "bhk": lead.preferred_bhk,
            "budget": budget_display,
        },
    )

    db.commit()
    db.refresh(lead)

    try:
        from app.services.automation_service import trigger_high_priority_lead, trigger_lead_created

        trigger_lead_created(db=db, agency_id=agency_id, lead_id=lead.id)
        trigger_high_priority_lead(db=db, agency_id=agency_id, lead_id=lead.id)
    except Exception:
        pass

    return lead_to_response(lead)


def list_leads(
    db: Session,
    agency_id: int,
    search: Optional[str] = None,
    status_filter: Optional[str] = None,
    temperature_filter: Optional[str] = None,
    property_type: Optional[str] = None,
    bhk: Optional[str] = None,
    city: Optional[str] = None,
    source: Optional[str] = None,
    assigned_rep_id: Optional[int] = None,
    min_budget: Optional[float] = None,
    max_budget: Optional[float] = None,
    is_demo: Optional[bool] = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
    page: Optional[int] = None,
    page_size: Optional[int] = None,
) -> Union[List[LeadResponse], LeadListResponse]:
    query = (
        db.query(Lead)
        .options(joinedload(Lead.assigned_rep), joinedload(Lead.activities))
        .filter(Lead.agency_id == agency_id)
    )

    if search:
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Lead.full_name.ilike(term),
                Lead.name.ilike(term),
                Lead.email.ilike(term),
                Lead.phone_number.ilike(term),
                Lead.phone.ilike(term),
                Lead.preferred_locality.ilike(term),
                Lead.preferred_city.ilike(term),
                Lead.company.ilike(term),
            )
        )

    if status_filter and status_filter.lower() != "all":
        query = query.filter(Lead.lead_status == status_filter.lower())

    if temperature_filter and temperature_filter.lower() != "all":
        query = query.filter(Lead.lead_temperature == temperature_filter.lower())

    if property_type and property_type.lower() != "all":
        query = query.filter(Lead.preferred_property_type.ilike(property_type))

    if bhk and bhk.lower() != "all":
        query = query.filter(Lead.preferred_bhk.ilike(bhk))

    if city and city.lower() != "all":
        query = query.filter(Lead.preferred_city.ilike(city))

    if source and source.lower() != "all":
        query = query.filter(Lead.lead_source == source.lower())

    if assigned_rep_id is not None:
        query = query.filter(Lead.assigned_rep_id == assigned_rep_id)

    if min_budget is not None:
        query = query.filter(
            or_(Lead.budget_max >= min_budget, Lead.budget_min >= min_budget)
        )

    if max_budget is not None:
        query = query.filter(
            or_(Lead.budget_min <= max_budget, Lead.budget_max <= max_budget)
        )

    if is_demo is not None:
        query = query.filter(Lead.is_demo == is_demo)

    # Sort column
    sort_attr = Lead.created_at
    if sort_by == "updated_at":
        sort_attr = Lead.updated_at
    elif sort_by == "budget_max":
        sort_attr = Lead.budget_max
    elif sort_by == "lead_score":
        sort_attr = Lead.lead_score
    elif sort_by == "full_name":
        sort_attr = Lead.full_name

    if sort_order == "asc":
        query = query.order_by(sort_attr.asc(), Lead.id.asc())
    else:
        query = query.order_by(sort_attr.desc(), Lead.id.desc())

    if page is not None and page_size is not None:
        total = query.count()
        offset = (page - 1) * page_size
        items = query.offset(offset).limit(page_size).all()
        total_pages = (total + page_size - 1) // page_size if page_size > 0 else 1
        return LeadListResponse(
            items=[lead_to_response(l) for l in items],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    # Plain list return for backward compatibility
    items = query.all()
    return [lead_to_response(l) for l in items]


def get_lead_details(
    db: Session, agency_id: int, lead_id: int
) -> Optional[LeadDetailsResponse]:
    lead = (
        db.query(Lead)
        .options(
            joinedload(Lead.assigned_rep),
            joinedload(Lead.activities).joinedload(LeadActivity.user),
            joinedload(Lead.appointments),
            joinedload(Lead.summaries),
        )
        .filter(Lead.id == lead_id, Lead.agency_id == agency_id)
        .first()
    )
    if not lead:
        return None

    qual = score_lead_profile(
        {
            "name": lead.full_name or lead.name,
            "email": lead.email,
            "company": lead.company,
            "company_size": lead.company_size,
            "product_interest": lead.product_interest,
            "budget": lead.budget,
            "requirements": lead.requirements,
            "timeline": lead.timeline,
        }
    )

    activities = [
        activity_to_response(act)
        for act in sorted(lead.activities, key=lambda a: a.created_at, reverse=True)
    ]

    from app.schemas.crm import AppointmentResponse, CallSummaryResponse

    appts = [
        AppointmentResponse(
            id=row.id,
            lead_id=row.lead_id,
            lead_name=lead.full_name or lead.name,
            company=lead.company,
            scheduled_date=row.scheduled_date,
            scheduled_time=row.scheduled_time,
            topic=row.topic,
            status=row.status,
            created_at=row.created_at,
        )
        for row in sorted(lead.appointments, key=lambda a: (a.scheduled_date, a.scheduled_time))
    ]

    sums = [
        CallSummaryResponse(
            id=row.id,
            session_id=row.session_id,
            lead_id=row.lead_id,
            customer_name=row.customer_name,
            company=row.company,
            requirements=row.requirements,
            product_interest=row.product_interest,
            budget=row.budget,
            sentiment=row.sentiment,
            lead_score=row.lead_score,
            lead_category=row.lead_category,
            objections=_safe_json_list(row.objections_json),
            next_action=row.next_action,
            appointment_status=row.appointment_status,
            created_at=row.created_at,
        )
        for row in sorted(lead.summaries, key=lambda s: s.created_at, reverse=True)
    ]

    return LeadDetailsResponse(
        lead=lead_to_response(lead),
        activities=activities,
        appointments=appts,
        summaries=sums,
        qualification_breakdown=qual.breakdown,
        model_disclaimer=qual.model_disclaimer,
    )


def update_lead(
    db: Session,
    agency_id: int,
    lead_id: int,
    payload: LeadUpdate,
    current_user_id: Optional[int] = None,
) -> Optional[LeadResponse]:
    lead = (
        db.query(Lead)
        .options(joinedload(Lead.assigned_rep))
        .filter(Lead.id == lead_id, Lead.agency_id == agency_id)
        .first()
    )
    if not lead:
        return None

    updates = payload.model_dump(exclude_unset=True)
    objections = updates.pop("objections", None)

    # Validate rep assignment if being changed
    if "assigned_rep_id" in updates and updates["assigned_rep_id"] is not None:
        rep_id = updates["assigned_rep_id"]
        rep = db.query(User).filter(User.id == rep_id, User.agency_id == agency_id).first()
        if not rep:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Assigned sales representative #{rep_id} does not belong to your agency.",
            )
        if lead.assigned_rep_id != rep_id:
            record_activity(
                db=db,
                agency_id=agency_id,
                lead_id=lead.id,
                activity_type="rep_assigned",
                title=f"Sales rep assigned: {rep.name}",
                description=f"Assigned to {rep.name} ({rep.email})",
                user_id=current_user_id,
            )

    # Check status change
    if "lead_status" in updates and updates["lead_status"] != lead.lead_status:
        old_status = lead.lead_status
        new_status = updates["lead_status"]
        if new_status == "converted" and not lead.converted_at:
            lead.converted_at = datetime.now(timezone.utc)
        record_activity(
            db=db,
            agency_id=agency_id,
            lead_id=lead.id,
            activity_type="status_changed",
            title=f"Status changed to {new_status.replace('_', ' ').title()}",
            description=f"Moved from '{old_status}' to '{new_status}'",
            user_id=current_user_id,
            details={"old_status": old_status, "new_status": new_status},
        )

    # Check temperature change
    if "lead_temperature" in updates and updates["lead_temperature"] != lead.lead_temperature:
        old_temp = lead.lead_temperature
        new_temp = updates["lead_temperature"]
        record_activity(
            db=db,
            agency_id=agency_id,
            lead_id=lead.id,
            activity_type="temperature_changed",
            title=f"Lead temperature set to {new_temp.upper()}",
            description=f"Adjusted from '{old_temp}' to '{new_temp}'",
            user_id=current_user_id,
            details={"old_temperature": old_temp, "new_temperature": new_temp},
        )

    # Sync name and full_name
    if "full_name" in updates:
        updates["name"] = updates["full_name"]
    elif "name" in updates:
        updates["full_name"] = updates["name"]

    # Sync phone and phone_number
    if "phone_number" in updates:
        updates["phone"] = updates["phone_number"]
    elif "phone" in updates:
        updates["phone_number"] = updates["phone"]

    # Re-generate budget string if numeric limits changed
    min_b = updates.get("budget_min", lead.budget_min)
    max_b = updates.get("budget_max", lead.budget_max)
    if "budget_min" in updates or "budget_max" in updates:
        if "budget" not in updates:
            updates["budget"] = format_budget_range(min_b, max_b)

    for field, val in updates.items():
        setattr(lead, field, val)

    if objections is not None:
        lead.objections_json = json.dumps(objections)

    lead.updated_at = datetime.now(timezone.utc)
    if "lead_score" not in updates:
        try:
            from app.services import intelligence_service
            intelligence_service.recalculate_lead_intelligence(
                db=db,
                agency_id=agency_id,
                lead_id=lead.id,
                trigger_event="lead_updated",
                force_record=False,
                commit=False,
            )
        except Exception:
            pass
    db.commit()
    db.refresh(lead)

    try:
        from app.services.automation_service import trigger_high_priority_lead

        trigger_high_priority_lead(db=db, agency_id=agency_id, lead_id=lead.id)
    except Exception:
        pass

    return lead_to_response(lead)


def assign_lead_rep(
    db: Session,
    agency_id: int,
    lead_id: int,
    assigned_rep_id: Optional[int],
    current_user_id: Optional[int] = None,
    notes: Optional[str] = None,
) -> LeadResponse:
    lead = (
        db.query(Lead)
        .options(joinedload(Lead.assigned_rep))
        .filter(Lead.id == lead_id, Lead.agency_id == agency_id)
        .first()
    )
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found in this agency.",
        )

    rep_name = "Unassigned"
    if assigned_rep_id:
        rep = db.query(User).filter(User.id == assigned_rep_id, User.agency_id == agency_id).first()
        if not rep:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Assigned sales representative #{assigned_rep_id} does not belong to your agency.",
            )
        rep_name = rep.name

    lead.assigned_rep_id = assigned_rep_id
    lead.updated_at = datetime.now(timezone.utc)

    record_activity(
        db=db,
        agency_id=agency_id,
        lead_id=lead.id,
        activity_type="rep_assigned",
        title=f"Assigned to {rep_name}",
        description=notes or f"Lead assigned to {rep_name}",
        user_id=current_user_id,
        details={"assigned_rep_id": assigned_rep_id, "rep_name": rep_name},
    )

    db.commit()
    db.refresh(lead)
    return lead_to_response(lead)


def update_lead_status(
    db: Session,
    agency_id: int,
    lead_id: int,
    new_status: str,
    current_user_id: Optional[int] = None,
    notes: Optional[str] = None,
) -> LeadResponse:
    lead = (
        db.query(Lead)
        .options(joinedload(Lead.assigned_rep))
        .filter(Lead.id == lead_id, Lead.agency_id == agency_id)
        .first()
    )
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found in this agency.",
        )

    old_status = lead.lead_status
    lead.lead_status = new_status
    if new_status == "converted" and not lead.converted_at:
        lead.converted_at = datetime.now(timezone.utc)
    lead.updated_at = datetime.now(timezone.utc)

    record_activity(
        db=db,
        agency_id=agency_id,
        lead_id=lead.id,
        activity_type="status_changed",
        title=f"Status: {new_status.replace('_', ' ').title()}",
        description=notes or f"Status changed from {old_status} to {new_status}",
        user_id=current_user_id,
        details={"old_status": old_status, "new_status": new_status},
    )

    try:
        from app.services import intelligence_service
        intelligence_service.recalculate_lead_intelligence(
            db=db,
            agency_id=agency_id,
            lead_id=lead.id,
            trigger_event="status_changed",
            force_record=True,
            commit=False,
        )
    except Exception:
        pass

    db.commit()
    db.refresh(lead)
    return lead_to_response(lead)


def add_lead_note_activity(
    db: Session,
    agency_id: int,
    lead_id: int,
    note: str,
    current_user_id: Optional[int] = None,
) -> LeadActivityResponse:
    lead = db.query(Lead).filter(Lead.id == lead_id, Lead.agency_id == agency_id).first()
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead #{lead_id} not found in this agency.",
        )

    act = record_activity(
        db=db,
        agency_id=agency_id,
        lead_id=lead_id,
        activity_type="note_added",
        title="Note added",
        description=note,
        user_id=current_user_id,
    )
    lead.updated_at = datetime.now(timezone.utc)
    try:
        from app.services import intelligence_service
        intelligence_service.recalculate_lead_intelligence(
            db=db,
            agency_id=agency_id,
            lead_id=lead.id,
            trigger_event="note_added",
            force_record=False,
            commit=False,
        )
    except Exception:
        pass
    db.commit()
    db.refresh(act)
    return activity_to_response(act)


def delete_lead(db: Session, agency_id: int, lead_id: int) -> bool:
    lead = db.query(Lead).filter(Lead.id == lead_id, Lead.agency_id == agency_id).first()
    if not lead:
        return False
    db.delete(lead)
    db.commit()
    return True


def get_lead_summary(db: Session, agency_id: int) -> LeadSummaryResponse:
    leads = db.query(Lead).filter(Lead.agency_id == agency_id).all()
    total = len(leads)
    new_l = sum(1 for l in leads if l.lead_status == "new")
    contacted_l = sum(1 for l in leads if l.lead_status == "contacted")
    qualified_l = sum(1 for l in leads if l.lead_status == "qualified")
    site_visit_l = sum(1 for l in leads if l.lead_status == "site_visit")
    negotiation_l = sum(1 for l in leads if l.lead_status == "negotiation")
    converted_l = sum(1 for l in leads if l.lead_status == "converted")
    lost_l = sum(1 for l in leads if l.lead_status == "lost")

    hot_l = sum(1 for l in leads if (l.lead_temperature or "").lower() == "hot" or l.lead_category == "HOT")
    warm_l = sum(1 for l in leads if (l.lead_temperature or "").lower() == "warm" or l.lead_category == "WARM")
    cold_l = sum(1 for l in leads if (l.lead_temperature or "").lower() == "cold" or l.lead_category == "COLD")

    demo_l = sum(1 for l in leads if l.is_demo)
    verified_l = total - demo_l

    return LeadSummaryResponse(
        total_leads=total,
        new_leads=new_l,
        contacted_leads=contacted_l,
        qualified_leads=qualified_l,
        site_visit_leads=site_visit_l,
        negotiation_leads=negotiation_l,
        converted_leads=converted_l,
        lost_leads=lost_l,
        hot_leads=hot_l,
        warm_leads=warm_l,
        cold_leads=cold_l,
        demo_leads=demo_l,
        verified_leads=verified_l,
    )


def seed_demo_leads(
    db: Session, agency_id: int, current_user_id: Optional[int] = None
) -> List[LeadResponse]:
    # Check if demo leads already seeded for this agency
    existing_demos = db.query(Lead).filter(Lead.agency_id == agency_id, Lead.is_demo == True).count()
    if existing_demos > 0:
        return [
            lead_to_response(l)
            for l in db.query(Lead).filter(Lead.agency_id == agency_id, Lead.is_demo == True).all()
        ]

    demo_data = [
        {
            "full_name": "Rajesh & Meera Sharma",
            "email": "rajesh.sharma@techcorp.in",
            "phone_number": "+91 98450 12345",
            "whatsapp_number": "+91 98450 12345",
            "budget_min": 17500000.0,
            "budget_max": 22000000.0,
            "preferred_city": "Bengaluru",
            "preferred_locality": "Sarjapur Road / Whitefield",
            "preferred_property_type": "Apartment",
            "preferred_bhk": "3 BHK",
            "preferred_area_min": 1600.0,
            "preferred_area_max": 2000.0,
            "purpose": "buy",
            "lead_source": "website",
            "lead_status": "qualified",
            "lead_temperature": "hot",
            "notes": "Looking for gated community near international schools. Ready to book within 30 days.",
            "is_demo": True,
        },
        {
            "full_name": "Amitabh Deshmukh",
            "email": "amitabh.d@horizonfin.com",
            "phone_number": "+91 98201 54321",
            "whatsapp_number": "+91 98201 54321",
            "budget_min": 22000000.0,
            "budget_max": 28000000.0,
            "preferred_city": "Mumbai",
            "preferred_locality": "Powai / Hiranandani",
            "preferred_property_type": "Apartment",
            "preferred_bhk": "2 BHK",
            "preferred_area_min": 850.0,
            "preferred_area_max": 1100.0,
            "purpose": "buy",
            "lead_source": "referral",
            "lead_status": "site_visit",
            "lead_temperature": "hot",
            "notes": "Prefers lake view floor with 2 reserved parking slots. Pre-approved home loan from HDFC.",
            "is_demo": True,
        },
        {
            "full_name": "Siddharth & Ananya Rao",
            "email": "siddharth.rao@investcloud.io",
            "phone_number": "+91 97400 98765",
            "whatsapp_number": "+91 97400 98765",
            "budget_min": 32000000.0,
            "budget_max": 40000000.0,
            "preferred_city": "Pune",
            "preferred_locality": "Baner Hills",
            "preferred_property_type": "Villa",
            "preferred_bhk": "4+ BHK",
            "preferred_area_min": 3000.0,
            "preferred_area_max": 4200.0,
            "purpose": "buy",
            "lead_source": "advertisement",
            "lead_status": "contacted",
            "lead_temperature": "warm",
            "notes": "Desires private garden, solar backup, and East-facing entrance. Scheduled call for this Saturday.",
            "is_demo": True,
        },
        {
            "full_name": "Kavitha Sundaram",
            "email": "kavitha.s@biopharma.org",
            "phone_number": "+91 94440 23456",
            "whatsapp_number": "+91 94440 23456",
            "budget_min": 14000000.0,
            "budget_max": 18000000.0,
            "preferred_city": "Hyderabad",
            "preferred_locality": "Kokapet / Gachibowli",
            "preferred_property_type": "Apartment",
            "preferred_bhk": "3 BHK",
            "preferred_area_min": 1700.0,
            "preferred_area_max": 2100.0,
            "purpose": "invest",
            "lead_source": "social_media",
            "lead_status": "new",
            "lead_temperature": "warm",
            "notes": "Looking for high rental yield property in IT corridor near Financial District.",
            "is_demo": True,
        },
        {
            "full_name": "Vikramaditya Singhania",
            "email": "vikram.singh@capitalgrp.com",
            "phone_number": "+91 99100 87654",
            "whatsapp_number": "+91 99100 87654",
            "budget_min": 38000000.0,
            "budget_max": 50000000.0,
            "preferred_city": "Gurugram",
            "preferred_locality": "Golf Course Extension / DLF Phase 5",
            "preferred_property_type": "Plot",
            "preferred_bhk": "Commercial",
            "preferred_area_min": 3500.0,
            "preferred_area_max": 5000.0,
            "purpose": "invest",
            "lead_source": "walk_in",
            "lead_status": "negotiation",
            "lead_temperature": "hot",
            "notes": "Clear title corner plot requirement. Cash purchase, immediate registry.",
            "is_demo": True,
        },
        {
            "full_name": "Arun Kumar Swaminathan",
            "email": "arun.swami@logistics.co.in",
            "phone_number": "+91 98401 67890",
            "whatsapp_number": "+91 98401 67890",
            "budget_min": 9000000.0,
            "budget_max": 12500000.0,
            "preferred_city": "Chennai",
            "preferred_locality": "OMR Tech Corridor",
            "preferred_property_type": "Apartment",
            "preferred_bhk": "2 BHK",
            "preferred_area_min": 1050.0,
            "preferred_area_max": 1300.0,
            "purpose": "buy",
            "lead_source": "website",
            "lead_status": "converted",
            "lead_temperature": "warm",
            "notes": "First-time home buyer, booked unit 402 at lakeside enclave.",
            "is_demo": True,
        },
    ]

    created_leads: List[Lead] = []
    for data in demo_data:
        lead = Lead(
            agency_id=agency_id,
            full_name=data["full_name"],
            name=data["full_name"],
            email=data["email"],
            phone_number=data["phone_number"],
            phone=data["phone_number"],
            whatsapp_number=data["whatsapp_number"],
            budget_min=data["budget_min"],
            budget_max=data["budget_max"],
            budget=format_budget_range(data["budget_min"], data["budget_max"]),
            preferred_city=data["preferred_city"],
            preferred_locality=data["preferred_locality"],
            preferred_property_type=data["preferred_property_type"],
            preferred_bhk=data["preferred_bhk"],
            preferred_area_min=data["preferred_area_min"],
            preferred_area_max=data["preferred_area_max"],
            purpose=data["purpose"],
            lead_source=data["lead_source"],
            lead_status=data["lead_status"],
            lead_temperature=data["lead_temperature"],
            notes=data["notes"],
            is_demo=True,
            lead_score=85 if data["lead_temperature"] == "hot" else 65,
            lead_category=data["lead_temperature"].upper(),
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        db.add(lead)
        db.flush()

        record_activity(
            db=db,
            agency_id=agency_id,
            lead_id=lead.id,
            activity_type="lead_created",
            title=f"Demo Lead: {data['full_name']}",
            description=f"Seeded demonstration buyer requirement in {data['preferred_city']}.",
            user_id=current_user_id,
            details={"demo": True, "locality": data["preferred_locality"]},
        )
        created_leads.append(lead)

    db.commit()
    for l in created_leads:
        db.refresh(l)

    return [lead_to_response(l) for l in created_leads]
