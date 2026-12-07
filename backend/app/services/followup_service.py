from datetime import date, datetime, timedelta, timezone
import json
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session

from app.models.entities import Appointment, CallSummary, FollowUp, HandoffRequest, Notification
from app.models.lead import Lead, LeadActivity
from app.models.user import User
from app.schemas.followup import (
    FollowUpCompleteRequest,
    FollowUpCreate,
    FollowUpListResponse,
    FollowUpRescheduleRequest,
    FollowUpResponse,
    FollowUpSuggestion,
    FollowUpUpdate,
)


def _today_str() -> str:
    return date.today().isoformat()


def _to_response(fu: FollowUp, db: Session) -> FollowUpResponse:
    lead = db.query(Lead).filter(Lead.id == fu.lead_id).first()
    rep = db.query(User).filter(User.id == fu.assigned_rep_id).first() if fu.assigned_rep_id else None

    lead_name = lead.full_name or lead.name if lead else None
    lead_phone = lead.phone_number or lead.phone if lead else None

    return FollowUpResponse(
        id=fu.id,
        agency_id=fu.agency_id,
        lead_id=fu.lead_id,
        lead_name=lead_name,
        lead_phone=lead_phone,
        lead_temperature=lead.lead_temperature if lead else None,
        lead_status=lead.lead_status if lead else None,
        assigned_rep_id=fu.assigned_rep_id,
        assigned_rep_name=rep.name if rep else None,
        title=fu.title,
        description=fu.description,
        followup_type=fu.followup_type,
        scheduled_date=fu.scheduled_date,
        scheduled_time=fu.scheduled_time,
        priority=fu.priority,
        status=fu.status,
        reminder_minutes_before=fu.reminder_minutes_before,
        completion_notes=fu.completion_notes,
        created_at=fu.created_at,
        updated_at=fu.updated_at,
    )


def create_followup(
    db: Session,
    agency_id: int,
    payload: FollowUpCreate,
    current_user_id: Optional[int] = None,
) -> FollowUpResponse:
    lead = db.query(Lead).filter(Lead.id == payload.lead_id, Lead.agency_id == agency_id).first()
    if not lead:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Lead with ID {payload.lead_id} not found in this agency.",
        )

    assigned_rep_id = payload.assigned_rep_id or lead.assigned_rep_id or current_user_id

    fu = FollowUp(
        agency_id=agency_id,
        lead_id=payload.lead_id,
        assigned_rep_id=assigned_rep_id,
        title=payload.title,
        description=payload.description,
        followup_type=payload.followup_type,
        scheduled_date=payload.scheduled_date,
        scheduled_time=payload.scheduled_time,
        priority=payload.priority,
        status="pending",
        reminder_minutes_before=payload.reminder_minutes_before,
    )
    db.add(fu)
    db.flush()

    # Lead Activity Timeline logging
    activity = LeadActivity(
        agency_id=agency_id,
        lead_id=payload.lead_id,
        activity_type="followup_created",
        title=f"Follow-up scheduled: {payload.title}",
        description=f"Type: {payload.followup_type.capitalize()} | Date: {payload.scheduled_date} at {payload.scheduled_time} | Priority: {payload.priority.capitalize()}",
    )
    db.add(activity)

    # In-app notification for assigned representative if different from creator
    if assigned_rep_id and assigned_rep_id != current_user_id:
        notif = Notification(
            agency_id=agency_id,
            user_id=assigned_rep_id,
            title=f"New Task Assigned: {payload.title}",
            message=f"Follow-up with {lead.full_name or lead.name or 'Lead'} on {payload.scheduled_date} at {payload.scheduled_time}.",
            category="followup",
            priority=payload.priority,
            link_url=f"/followups?lead_id={lead.id}",
        )
        db.add(notif)

    try:
        from app.services import intelligence_service
        intelligence_service.recalculate_lead_intelligence(
            db=db,
            agency_id=agency_id,
            lead_id=payload.lead_id,
            trigger_event="followup_created",
            force_record=False,
            commit=False,
        )
    except Exception:
        pass

    db.commit()
    db.refresh(fu)

    try:
        from app.services.automation_service import trigger_followup_event

        trigger_followup_event(db=db, agency_id=agency_id, followup_id=fu.id, event_type="followup_created")
    except Exception:
        pass

    return _to_response(fu, db)


def list_followups(
    db: Session,
    agency_id: int,
    rep_id: Optional[int] = None,
    lead_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    priority: Optional[str] = None,
    date_filter: Optional[str] = None,
    search: Optional[str] = None,
) -> FollowUpListResponse:
    today = _today_str()

    # Query all follow-ups for agency to compute aggregate counts
    base_query = db.query(FollowUp).filter(FollowUp.agency_id == agency_id)
    if rep_id:
        base_query = base_query.filter(FollowUp.assigned_rep_id == rep_id)

    all_items = base_query.all()
    today_count = sum(1 for f in all_items if f.scheduled_date == today and f.status == "pending")
    overdue_count = sum(1 for f in all_items if f.scheduled_date < today and f.status == "pending")
    upcoming_count = sum(1 for f in all_items if f.scheduled_date > today and f.status == "pending")
    completed_count = sum(1 for f in all_items if f.status == "completed")

    query = base_query

    if lead_id:
        query = query.filter(FollowUp.lead_id == lead_id)
    if status_filter:
        query = query.filter(FollowUp.status == status_filter)
    if priority:
        query = query.filter(FollowUp.priority == priority)

    if date_filter == "today":
        query = query.filter(FollowUp.scheduled_date == today)
    elif date_filter == "overdue":
        query = query.filter(FollowUp.scheduled_date < today, FollowUp.status == "pending")
    elif date_filter == "upcoming":
        query = query.filter(FollowUp.scheduled_date > today, FollowUp.status == "pending")
    elif date_filter and date_filter not in ("all", ""):
        query = query.filter(FollowUp.scheduled_date == date_filter)

    if search:
        search_pattern = f"%{search.strip()}%"
        # Join with Lead to support searching by lead name
        query = query.outerjoin(Lead, FollowUp.lead_id == Lead.id).filter(
            or_(
                FollowUp.title.ilike(search_pattern),
                FollowUp.description.ilike(search_pattern),
                Lead.full_name.ilike(search_pattern),
                Lead.name.ilike(search_pattern),
                Lead.phone_number.ilike(search_pattern),
            )
        )

    # Order by status (pending first), then scheduled_date ascending, then scheduled_time
    followups = query.order_by(
        FollowUp.status.asc(),
        FollowUp.scheduled_date.asc(),
        FollowUp.scheduled_time.asc(),
    ).all()

    items = [_to_response(fu, db) for fu in followups]

    return FollowUpListResponse(
        items=items,
        total=len(items),
        today_count=today_count,
        overdue_count=overdue_count,
        upcoming_count=upcoming_count,
        completed_count=completed_count,
    )


def get_followup(db: Session, agency_id: int, followup_id: int) -> FollowUpResponse:
    fu = db.query(FollowUp).filter(FollowUp.id == followup_id, FollowUp.agency_id == agency_id).first()
    if not fu:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Follow-up with ID {followup_id} not found.",
        )
    return _to_response(fu, db)


def update_followup(
    db: Session,
    agency_id: int,
    followup_id: int,
    payload: FollowUpUpdate,
    current_user_id: Optional[int] = None,
) -> FollowUpResponse:
    fu = db.query(FollowUp).filter(FollowUp.id == followup_id, FollowUp.agency_id == agency_id).first()
    if not fu:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Follow-up with ID {followup_id} not found.",
        )

    prev_status = fu.status
    prev_date = fu.scheduled_date
    prev_time = fu.scheduled_time

    if payload.title is not None:
        fu.title = payload.title
    if payload.description is not None:
        fu.description = payload.description
    if payload.followup_type is not None:
        fu.followup_type = payload.followup_type
    if payload.scheduled_date is not None:
        fu.scheduled_date = payload.scheduled_date
    if payload.scheduled_time is not None:
        fu.scheduled_time = payload.scheduled_time
    if payload.priority is not None:
        fu.priority = payload.priority
    if payload.status is not None:
        fu.status = payload.status
    if payload.assigned_rep_id is not None:
        fu.assigned_rep_id = payload.assigned_rep_id
    if payload.reminder_minutes_before is not None:
        fu.reminder_minutes_before = payload.reminder_minutes_before
    if payload.completion_notes is not None:
        fu.completion_notes = payload.completion_notes

    # Log changes to LeadActivity
    if payload.status and payload.status != prev_status:
        activity = LeadActivity(
            agency_id=agency_id,
            lead_id=fu.lead_id,
            activity_type=f"followup_{payload.status}",
            title=f"Follow-up {payload.status}: {fu.title}",
            description=f"Status changed from '{prev_status}' to '{payload.status}'. Notes: {fu.completion_notes or 'None'}",
        )
        db.add(activity)
    elif (payload.scheduled_date and payload.scheduled_date != prev_date) or (
        payload.scheduled_time and payload.scheduled_time != prev_time
    ):
        activity = LeadActivity(
            agency_id=agency_id,
            lead_id=fu.lead_id,
            activity_type="followup_rescheduled",
            title=f"Follow-up rescheduled: {fu.title}",
            description=f"Rescheduled from {prev_date} {prev_time} to {fu.scheduled_date} {fu.scheduled_time}.",
        )
        db.add(activity)

    try:
        from app.services import intelligence_service
        intelligence_service.recalculate_lead_intelligence(
            db=db,
            agency_id=agency_id,
            lead_id=fu.lead_id,
            trigger_event="followup_updated",
            force_record=False,
            commit=False,
        )
    except Exception:
        pass

    db.commit()
    db.refresh(fu)
    return _to_response(fu, db)


def complete_followup(
    db: Session,
    agency_id: int,
    followup_id: int,
    completion_notes: Optional[str] = None,
) -> FollowUpResponse:
    fu = db.query(FollowUp).filter(FollowUp.id == followup_id, FollowUp.agency_id == agency_id).first()
    if not fu:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Follow-up with ID {followup_id} not found.",
        )

    fu.status = "completed"
    if completion_notes:
        fu.completion_notes = completion_notes

    activity = LeadActivity(
        agency_id=agency_id,
        lead_id=fu.lead_id,
        activity_type="followup_completed",
        title=f"Completed follow-up: {fu.title}",
        description=f"Notes: {completion_notes or 'Marked complete without additional notes.'}",
    )
    db.add(activity)

    try:
        from app.services import intelligence_service
        intelligence_service.recalculate_lead_intelligence(
            db=db,
            agency_id=agency_id,
            lead_id=fu.lead_id,
            trigger_event="followup_completed",
            force_record=True,
            commit=False,
        )
    except Exception:
        pass

    db.commit()
    db.refresh(fu)
    return _to_response(fu, db)


def reschedule_followup(
    db: Session,
    agency_id: int,
    followup_id: int,
    new_date: str,
    new_time: str,
    reason: Optional[str] = None,
) -> FollowUpResponse:
    fu = db.query(FollowUp).filter(FollowUp.id == followup_id, FollowUp.agency_id == agency_id).first()
    if not fu:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Follow-up with ID {followup_id} not found.",
        )

    old_date = fu.scheduled_date
    old_time = fu.scheduled_time
    fu.scheduled_date = new_date
    fu.scheduled_time = new_time
    fu.status = "pending"

    activity = LeadActivity(
        agency_id=agency_id,
        lead_id=fu.lead_id,
        activity_type="followup_rescheduled",
        title=f"Rescheduled follow-up: {fu.title}",
        description=f"Moved from {old_date} {old_time} to {new_date} {new_time}. Reason: {reason or 'None provided'}",
    )
    db.add(activity)

    try:
        from app.services import intelligence_service
        intelligence_service.recalculate_lead_intelligence(
            db=db,
            agency_id=agency_id,
            lead_id=fu.lead_id,
            trigger_event="followup_completed",
            force_record=True,
            commit=False,
        )
    except Exception:
        pass

    db.commit()
    db.refresh(fu)
    return _to_response(fu, db)


def delete_followup(db: Session, agency_id: int, followup_id: int) -> bool:
    fu = db.query(FollowUp).filter(FollowUp.id == followup_id, FollowUp.agency_id == agency_id).first()
    if not fu:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Follow-up with ID {followup_id} not found.",
        )
    db.delete(fu)
    db.commit()
    return True


def generate_smart_suggestions(
    db: Session,
    agency_id: int,
    rep_id: Optional[int] = None,
) -> List[FollowUpSuggestion]:
    """Analyze CRM leads, call summaries, and handoff requests to generate intelligent follow-up suggestions."""
    suggestions: List[FollowUpSuggestion] = []
    today = date.today()
    today_str = today.isoformat()
    tomorrow_str = (today + timedelta(days=1)).isoformat()

    # Query leads belonging to agency
    leads_query = db.query(Lead).filter(Lead.agency_id == agency_id)
    if rep_id:
        leads_query = leads_query.filter(
            or_(Lead.assigned_rep_id == rep_id, Lead.assigned_rep_id.is_(None))
        )
    leads = leads_query.all()

    # Query existing pending follow-ups to avoid duplicate suggestions
    existing_pending = db.query(FollowUp).filter(
        FollowUp.agency_id == agency_id,
        FollowUp.status == "pending",
    ).all()
    leads_with_pending_fu = {fu.lead_id for fu in existing_pending}

    # Query pending handoffs
    pending_handoffs = db.query(HandoffRequest).filter(
        HandoffRequest.agency_id == agency_id,
        HandoffRequest.status == "pending",
    ).all()
    handoff_lead_ids = {h.lead_id: h for h in pending_handoffs if h.lead_id}

    for lead in leads:
        lead_name = lead.full_name or lead.name or f"Lead #{lead.id}"
        lead_phone = lead.phone_number or lead.phone

        # Rule 1: Pending Handoff Request takes highest priority
        if lead.id in handoff_lead_ids:
            h = handoff_lead_ids[lead.id]
            suggestions.append(
                FollowUpSuggestion(
                    id=f"handoff_{lead.id}",
                    lead_id=lead.id,
                    lead_name=lead_name,
                    lead_phone=lead_phone,
                    lead_temperature="hot",
                    lead_status=lead.lead_status,
                    suggested_title=f"Respond to Live Handoff Request: {lead_name}",
                    suggested_type="call",
                    suggested_priority="urgent",
                    suggested_date=today_str,
                    suggested_time="10:30",
                    reason=f"Customer requested human representative: '{h.reason}'. Immediate response advised.",
                    context_source="handoff_pending",
                )
            )
            continue

        # Skip if lead already has a pending follow-up scheduled
        if lead.id in leads_with_pending_fu:
            continue

        # Rule 2: Hot leads without scheduled follow-up
        if lead.lead_temperature == "hot" and lead.lead_status not in ("converted", "lost"):
            suggestions.append(
                FollowUpSuggestion(
                    id=f"hot_lead_{lead.id}",
                    lead_id=lead.id,
                    lead_name=lead_name,
                    lead_phone=lead_phone,
                    lead_temperature="hot",
                    lead_status=lead.lead_status,
                    suggested_title=f"Priority Call with Hot Buyer: {lead_name}",
                    suggested_type="call",
                    suggested_priority="high",
                    suggested_date=today_str,
                    suggested_time="11:00",
                    reason=f"High-intent buyer looking in {lead.preferred_city or 'preferred location'}. Timely outreach significantly improves conversion.",
                    context_source="temperature_inactivity",
                )
            )
            continue

        # Rule 3: Site visit stage lead needing confirmation or feedback
        if lead.lead_status == "site_visit":
            suggestions.append(
                FollowUpSuggestion(
                    id=f"site_visit_{lead.id}",
                    lead_id=lead.id,
                    lead_name=lead_name,
                    lead_phone=lead_phone,
                    lead_temperature=lead.lead_temperature,
                    lead_status=lead.lead_status,
                    suggested_title=f"Site Visit Coordination & Confirmation: {lead_name}",
                    suggested_type="meeting",
                    suggested_priority="high",
                    suggested_date=tomorrow_str,
                    suggested_time="14:00",
                    reason="Buyer is at the site visit milestone. Confirm schedule and directions.",
                    context_source="site_visit_stage",
                )
            )
            continue

        # Rule 4: Warm buyer interested in properties discussed
        if lead.lead_temperature == "warm" and lead.lead_status not in ("converted", "lost"):
            # Check recent call summary
            recent_summary = (
                db.query(CallSummary)
                .filter(CallSummary.lead_id == lead.id)
                .order_by(CallSummary.created_at.desc())
                .first()
            )
            if recent_summary and recent_summary.properties_discussed_json:
                try:
                    props = json.loads(recent_summary.properties_discussed_json)
                    if props:
                        prop_names = ", ".join(props[:2])
                        suggestions.append(
                            FollowUpSuggestion(
                                id=f"prop_interest_{lead.id}",
                                lead_id=lead.id,
                                lead_name=lead_name,
                                lead_phone=lead_phone,
                                lead_temperature="warm",
                                lead_status=lead.lead_status,
                                suggested_title=f"Send Brochure & Pricing for {prop_names}",
                                suggested_type="whatsapp",
                                suggested_priority="medium",
                                suggested_date=tomorrow_str,
                                suggested_time="11:30",
                                reason=f"Buyer discussed {prop_names} during recent conversation. Follow up with brochures and floor plans.",
                                context_source="property_interest",
                            )
                        )
                        continue
                except Exception:
                    pass

            # General warm lead reminder
            suggestions.append(
                FollowUpSuggestion(
                    id=f"warm_lead_{lead.id}",
                    lead_id=lead.id,
                    lead_name=lead_name,
                    lead_phone=lead_phone,
                    lead_temperature="warm",
                    lead_status=lead.lead_status,
                    suggested_title=f"Requirement Check & Inventory Update: {lead_name}",
                    suggested_type="whatsapp",
                    suggested_priority="medium",
                    suggested_date=tomorrow_str,
                    suggested_time="12:00",
                    reason=f"Warm lead with {lead.preferred_bhk or 'preferred'} requirements. Share newly matching property listings.",
                    context_source="warm_nurturing",
                )
            )

    return suggestions[:15]
