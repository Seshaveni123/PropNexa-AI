import re
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session

from app.models.entities import Appointment, Notification
from app.models.lead import Lead, LeadActivity
from app.models.property import Property
from app.models.user import User
from app.schemas.crm import (
    AppointmentCancelRequest,
    AppointmentResponse,
    AppointmentUpdate,
    RepresentativeAvailabilityResponse,
)

STANDARD_SLOTS = ["09:00", "10:30", "13:00", "14:30", "16:00"]
ACTIVE_APPT_STATUSES = [
    "Pending",
    "pending",
    "scheduled",
    "confirmed",
    "Confirmed",
    "Rescheduled",
    "rescheduled",
]


class AppointmentConflictError(Exception):
    """Raised when a requested appointment slot is already confirmed."""


class AppointmentValidationError(Exception):
    """Raised when date, time, or lead association is invalid."""


def _validate_date_time(scheduled_date: str, scheduled_time: str) -> None:
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", scheduled_date or ""):
        raise AppointmentValidationError("Date must be in YYYY-MM-DD format.")
    # Allow standard slots or any valid HH:MM 24-hr format
    if scheduled_time not in STANDARD_SLOTS and not re.match(r"^\d{1,2}:\d{2}$", scheduled_time or ""):
        raise AppointmentValidationError(
            f"Time '{scheduled_time}' is invalid. Use standard slots or HH:MM format."
        )


def _to_response(appt: Appointment, db: Session) -> AppointmentResponse:
    lead = db.query(Lead).filter(Lead.id == appt.lead_id).first()
    lead_name = (lead.full_name or lead.name) if lead else None
    lead_phone = (lead.phone_number or lead.phone) if lead else None
    company = lead.company if lead else None

    prop = (
        db.query(Property).filter(Property.id == appt.property_id).first()
        if appt.property_id
        else None
    )
    rep = (
        db.query(User).filter(User.id == appt.assigned_rep_id).first()
        if appt.assigned_rep_id
        else None
    )

    ext_sync_status: Optional[str] = None
    ext_event_id: Optional[str] = None
    try:
        from app.models.integration import ExternalCalendarEvent

        mapping = (
            db.query(ExternalCalendarEvent)
            .filter(ExternalCalendarEvent.appointment_id == appt.id)
            .first()
        )
        if mapping:
            ext_sync_status = mapping.sync_status
            ext_event_id = mapping.external_event_id
    except Exception:
        pass

    return AppointmentResponse(
        id=appt.id,
        agency_id=appt.agency_id or 1,
        lead_id=appt.lead_id,
        lead_name=lead_name,
        lead_phone=lead_phone,
        company=company,
        property_id=appt.property_id,
        property_title=prop.property_title if prop else None,
        property_city=prop.city if prop else None,
        assigned_rep_id=appt.assigned_rep_id,
        assigned_rep_name=rep.name if rep else None,
        appointment_type=appt.appointment_type or "site_visit",
        scheduled_date=appt.scheduled_date,
        scheduled_time=appt.scheduled_time,
        end_time=appt.end_time,
        location=appt.location or (f"{prop.project_name}, {prop.locality}" if prop else None),
        topic=appt.topic,
        status=appt.status,
        notes=appt.notes,
        reminder_minutes_before=appt.reminder_minutes_before or 60,
        external_sync_status=ext_sync_status,
        external_event_id=ext_event_id,
        created_at=appt.created_at,
        updated_at=appt.updated_at,
    )


def get_available_slots(
    db: Session,
    scheduled_date: str,
    rep_id: Optional[int] = None,
    agency_id: Optional[int] = None,
) -> List[str]:
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", scheduled_date or ""):
        raise AppointmentValidationError("Date must be in YYYY-MM-DD format.")

    query = db.query(Appointment.scheduled_time).filter(
        Appointment.scheduled_date == scheduled_date,
        Appointment.status.in_(ACTIVE_APPT_STATUSES),
    )
    if agency_id:
        query = query.filter(Appointment.agency_id == agency_id)
    if rep_id:
        query = query.filter(Appointment.assigned_rep_id == rep_id)

    booked_times = {row[0] for row in query.all()}
    return [slot for slot in STANDARD_SLOTS if slot not in booked_times]


def check_representative_availability(
    db: Session,
    rep_id: int,
    target_date: str,
    agency_id: int,
) -> RepresentativeAvailabilityResponse:
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", target_date or ""):
        raise AppointmentValidationError("Date must be in YYYY-MM-DD format.")

    rep = db.query(User).filter(User.id == rep_id, User.agency_id == agency_id).first()
    if not rep:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Representative with ID {rep_id} not found in this agency.",
        )

    booked_appts = (
        db.query(Appointment.scheduled_time)
        .filter(
            Appointment.agency_id == agency_id,
            Appointment.assigned_rep_id == rep_id,
            Appointment.scheduled_date == target_date,
            Appointment.status.in_(ACTIVE_APPT_STATUSES),
        )
        .all()
    )
    booked_slots = [r[0] for r in booked_appts]
    available_slots = [s for s in STANDARD_SLOTS if s not in booked_slots]

    return RepresentativeAvailabilityResponse(
        rep_id=rep_id,
        rep_name=rep.name,
        date=target_date,
        available=len(available_slots) > 0,
        booked_slots=booked_slots,
        available_slots=available_slots,
    )


def book_appointment(
    db: Session,
    lead_id: int,
    scheduled_date: str,
    scheduled_time: str,
    topic: Optional[str] = None,
    agency_id: int = 1,
    property_id: Optional[int] = None,
    assigned_rep_id: Optional[int] = None,
    appointment_type: str = "site_visit",
    end_time: Optional[str] = None,
    location: Optional[str] = None,
    notes: Optional[str] = None,
    reminder_minutes_before: int = 60,
    status: str = "Confirmed",
) -> AppointmentResponse:
    """Persist a confirmed appointment or site visit after verifying conflict prevention."""
    _validate_date_time(scheduled_date, scheduled_time)

    lead = db.query(Lead).filter(Lead.id == lead_id).first()
    if not lead:
        raise AppointmentValidationError(f"Lead {lead_id} does not exist.")

    # Match lead agency if lead is agency-scoped
    if hasattr(lead, "agency_id") and lead.agency_id:
        agency_id = lead.agency_id

    assigned_rep = assigned_rep_id or lead.assigned_rep_id

    # Conflict check 1: Representative double-booking
    if assigned_rep:
        rep_conflict = (
            db.query(Appointment)
            .filter(
                Appointment.agency_id == agency_id,
                Appointment.assigned_rep_id == assigned_rep,
                Appointment.scheduled_date == scheduled_date,
                Appointment.scheduled_time == scheduled_time,
                Appointment.status.in_(ACTIVE_APPT_STATUSES),
            )
            .first()
        )
        if rep_conflict:
            raise AppointmentConflictError(
                f"Sales representative is already booked on {scheduled_date} at {scheduled_time}."
            )

    # Conflict check 2: Exact lead slot double-booking
    lead_conflict = (
        db.query(Appointment)
        .filter(
            Appointment.lead_id == lead_id,
            Appointment.scheduled_date == scheduled_date,
            Appointment.scheduled_time == scheduled_time,
            Appointment.status.in_(ACTIVE_APPT_STATUSES),
        )
        .first()
    )
    if lead_conflict:
        raise AppointmentConflictError(
            f"Slot {scheduled_date} at {scheduled_time} is already booked for this buyer."
        )

    appt = Appointment(
        agency_id=agency_id,
        lead_id=lead_id,
        property_id=property_id,
        assigned_rep_id=assigned_rep,
        appointment_type=appointment_type or "site_visit",
        scheduled_date=scheduled_date,
        scheduled_time=scheduled_time,
        end_time=end_time,
        location=location,
        topic=topic or "PropNexa Property Site Visit & Consultation",
        status=status,
        notes=notes,
        reminder_minutes_before=reminder_minutes_before,
    )
    db.add(appt)
    db.flush()

    # Lead Activity Timeline logging
    activity = LeadActivity(
        agency_id=agency_id,
        lead_id=lead_id,
        activity_type="appointment_scheduled",
        title=f"{appointment_type.replace('_', ' ').title()} Scheduled",
        description=f"Date: {scheduled_date} at {scheduled_time} | Topic: {appt.topic} | Location: {location or 'Not specified'}",
    )
    db.add(activity)

    # In-app notification for assigned representative
    if assigned_rep:
        lead_name = (lead.full_name or lead.name) if lead else f"Lead #{lead_id}"
        notif = Notification(
            agency_id=agency_id,
            user_id=assigned_rep,
            title=f"Site Visit Scheduled: {lead_name}",
            message=f"{appointment_type.replace('_', ' ').title()} on {scheduled_date} at {scheduled_time}.",
            category="appointment",
            priority="high",
            link_url=f"/site-visits?lead_id={lead_id}",
        )
        db.add(notif)

    try:
        from app.services import intelligence_service
        intelligence_service.recalculate_lead_intelligence(
            db=db,
            agency_id=agency_id,
            lead_id=lead_id,
            trigger_event="appointment_scheduled",
            force_record=False,
            commit=False,
        )
    except Exception:
        pass

    db.commit()
    db.refresh(appt)

    try:
        from app.services.calendar_sync_service import sync_appointment_to_google

        sync_appointment_to_google(db=db, agency_id=agency_id, appointment_id=appt.id, user_id=assigned_rep)
    except Exception:
        pass
    try:
        from app.services.automation_service import trigger_appointment_event

        trigger_appointment_event(
            db=db, agency_id=agency_id, appointment_id=appt.id, event_type="appointment_scheduled"
        )
    except Exception:
        pass

    return _to_response(appt, db)


def list_appointments(
    db: Session,
    agency_id: int,
    rep_id: Optional[int] = None,
    lead_id: Optional[int] = None,
    property_id: Optional[int] = None,
    status_filter: Optional[str] = None,
    date_filter: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
) -> List[AppointmentResponse]:
    today_str = date.today().isoformat()
    query = db.query(Appointment).filter(Appointment.agency_id == agency_id)

    if rep_id:
        query = query.filter(Appointment.assigned_rep_id == rep_id)
    if lead_id:
        query = query.filter(Appointment.lead_id == lead_id)
    if property_id:
        query = query.filter(Appointment.property_id == property_id)
    if status_filter:
        query = query.filter(Appointment.status == status_filter)

    if date_filter == "today":
        query = query.filter(Appointment.scheduled_date == today_str)
    elif date_filter == "upcoming":
        query = query.filter(Appointment.scheduled_date >= today_str)
    elif date_filter and date_filter not in ("all", ""):
        query = query.filter(Appointment.scheduled_date == date_filter)

    if start_date:
        query = query.filter(Appointment.scheduled_date >= start_date)
    if end_date:
        query = query.filter(Appointment.scheduled_date <= end_date)

    appts = query.order_by(
        Appointment.scheduled_date.asc(),
        Appointment.scheduled_time.asc(),
    ).all()

    return [_to_response(a, db) for a in appts]


def get_appointment(db: Session, agency_id: int, appointment_id: int) -> AppointmentResponse:
    appt = (
        db.query(Appointment)
        .filter(Appointment.id == appointment_id, Appointment.agency_id == agency_id)
        .first()
    )
    if not appt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Appointment with ID {appointment_id} not found.",
        )
    return _to_response(appt, db)


def update_appointment(
    db: Session,
    agency_id: int,
    appointment_id: int,
    payload: AppointmentUpdate,
) -> AppointmentResponse:
    appt = (
        db.query(Appointment)
        .filter(Appointment.id == appointment_id, Appointment.agency_id == agency_id)
        .first()
    )
    if not appt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Appointment with ID {appointment_id} not found.",
        )

    prev_status = appt.status
    prev_date = appt.scheduled_date
    prev_time = appt.scheduled_time

    if payload.property_id is not None:
        appt.property_id = payload.property_id
    if payload.assigned_rep_id is not None:
        appt.assigned_rep_id = payload.assigned_rep_id
    if payload.appointment_type is not None:
        appt.appointment_type = payload.appointment_type
    if payload.scheduled_date is not None:
        appt.scheduled_date = payload.scheduled_date
    if payload.scheduled_time is not None:
        appt.scheduled_time = payload.scheduled_time
    if payload.end_time is not None:
        appt.end_time = payload.end_time
    if payload.location is not None:
        appt.location = payload.location
    if payload.topic is not None:
        appt.topic = payload.topic
    if payload.status is not None:
        appt.status = payload.status
    if payload.notes is not None:
        appt.notes = payload.notes
    if payload.reminder_minutes_before is not None:
        appt.reminder_minutes_before = payload.reminder_minutes_before

    # Check rep conflict if date/time or rep changed
    if (payload.scheduled_date or payload.scheduled_time or payload.assigned_rep_id) and appt.assigned_rep_id:
        conflict = (
            db.query(Appointment)
            .filter(
                Appointment.agency_id == agency_id,
                Appointment.assigned_rep_id == appt.assigned_rep_id,
                Appointment.scheduled_date == appt.scheduled_date,
                Appointment.scheduled_time == appt.scheduled_time,
                Appointment.id != appt.id,
                Appointment.status.in_(ACTIVE_APPT_STATUSES),
            )
            .first()
        )
        if conflict:
            raise AppointmentConflictError(
                f"Representative is already booked on {appt.scheduled_date} at {appt.scheduled_time}."
            )

    # Activity timeline logging & customer notification
    if payload.status and payload.status != prev_status:
        activity = LeadActivity(
            agency_id=agency_id,
            lead_id=appt.lead_id,
            activity_type=f"appointment_{payload.status.lower()}",
            title=f"Appointment status: {payload.status}",
            description=f"Status changed from {prev_status} to {payload.status}.",
        )
        db.add(activity)
        if appt.buyer_user_id:
            db.add(
                Notification(
                    agency_id=agency_id,
                    user_id=appt.buyer_user_id,
                    title=f"Site Visit {payload.status.title()}",
                    message=f"Your booking on {appt.scheduled_date} at {appt.scheduled_time} is now {payload.status}.",
                    category="appointment",
                    priority="medium",
                    link_url="/user/bookings",
                )
            )
    elif (payload.scheduled_date and payload.scheduled_date != prev_date) or (
        payload.scheduled_time and payload.scheduled_time != prev_time
    ):
        activity = LeadActivity(
            agency_id=agency_id,
            lead_id=appt.lead_id,
            activity_type="appointment_rescheduled",
            title="Appointment rescheduled",
            description=f"Rescheduled from {prev_date} {prev_time} to {appt.scheduled_date} {appt.scheduled_time}.",
        )
        db.add(activity)
        if appt.buyer_user_id:
            db.add(
                Notification(
                    agency_id=agency_id,
                    user_id=appt.buyer_user_id,
                    title="Site Visit Rescheduled",
                    message=f"Updated to {appt.scheduled_date} at {appt.scheduled_time}.",
                    category="appointment",
                    priority="high",
                    link_url="/user/bookings",
                )
            )

    try:
        from app.services import intelligence_service
        intelligence_service.recalculate_lead_intelligence(
            db=db,
            agency_id=agency_id,
            lead_id=appt.lead_id,
            trigger_event="appointment_updated",
            force_record=False,
            commit=False,
        )
    except Exception:
        pass

    db.commit()
    db.refresh(appt)

    try:
        from app.services.calendar_sync_service import sync_appointment_to_google

        sync_appointment_to_google(
            db=db, agency_id=agency_id, appointment_id=appt.id, user_id=appt.assigned_rep_id
        )
    except Exception:
        pass
    try:
        from app.services.automation_service import trigger_appointment_event

        if (payload.status or "").lower() == "cancelled":
            trigger_appointment_event(
                db=db, agency_id=agency_id, appointment_id=appt.id, event_type="appointment_cancelled"
            )
        elif (
            (payload.scheduled_date and payload.scheduled_date != prev_date)
            or (payload.scheduled_time and payload.scheduled_time != prev_time)
            or (payload.status or "").lower() == "rescheduled"
        ):
            trigger_appointment_event(
                db=db, agency_id=agency_id, appointment_id=appt.id, event_type="appointment_rescheduled"
            )
    except Exception:
        pass

    return _to_response(appt, db)


def cancel_appointment(
    db: Session,
    agency_id: int,
    appointment_id: int,
    reason: Optional[str] = None,
) -> AppointmentResponse:
    appt = (
        db.query(Appointment)
        .filter(Appointment.id == appointment_id, Appointment.agency_id == agency_id)
        .first()
    )
    if not appt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Appointment with ID {appointment_id} not found.",
        )

    appt.status = "cancelled"
    activity = LeadActivity(
        agency_id=agency_id,
        lead_id=appt.lead_id,
        activity_type="appointment_cancelled",
        title="Appointment cancelled",
        description=f"Cancellation reason: {reason or 'No reason provided'}",
    )
    db.add(activity)
    if appt.buyer_user_id:
        db.add(
            Notification(
                agency_id=agency_id,
                user_id=appt.buyer_user_id,
                title="Site Visit Cancelled",
                message=f"Booking on {appt.scheduled_date} at {appt.scheduled_time} was cancelled.",
                category="appointment",
                priority="medium",
                link_url="/user/bookings",
            )
        )

    try:
        from app.services import intelligence_service
        intelligence_service.recalculate_lead_intelligence(
            db=db,
            agency_id=agency_id,
            lead_id=appt.lead_id,
            trigger_event="appointment_updated",
            force_record=False,
            commit=False,
        )
    except Exception:
        pass

    db.commit()
    db.refresh(appt)

    try:
        from app.services.calendar_sync_service import sync_appointment_to_google

        sync_appointment_to_google(
            db=db, agency_id=agency_id, appointment_id=appt.id, user_id=appt.assigned_rep_id
        )
    except Exception:
        pass
    try:
        from app.services.automation_service import trigger_appointment_event

        trigger_appointment_event(
            db=db, agency_id=agency_id, appointment_id=appt.id, event_type="appointment_cancelled"
        )
    except Exception:
        pass

    return _to_response(appt, db)


def reschedule_appointment(
    db: Session,
    agency_id: int,
    appointment_id: int,
    new_date: str,
    new_time: str,
    reason: Optional[str] = None,
) -> AppointmentResponse:
    return update_appointment(
        db,
        agency_id=agency_id,
        appointment_id=appointment_id,
        payload=AppointmentUpdate(
            scheduled_date=new_date,
            scheduled_time=new_time,
            status="rescheduled",
            notes=f"Rescheduled reason: {reason}" if reason else None,
        ),
    )


def confirm_appointment(
    db: Session,
    agency_id: int,
    appointment_id: int,
) -> AppointmentResponse:
    return update_appointment(
        db,
        agency_id=agency_id,
        appointment_id=appointment_id,
        payload=AppointmentUpdate(status="Confirmed"),
    )


def complete_appointment(
    db: Session,
    agency_id: int,
    appointment_id: int,
    notes: Optional[str] = None,
) -> AppointmentResponse:
    return update_appointment(
        db,
        agency_id=agency_id,
        appointment_id=appointment_id,
        payload=AppointmentUpdate(status="Completed", notes=notes),
    )
