from datetime import date, datetime, timedelta, timezone
from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy import desc, func, or_
from sqlalchemy.orm import Session

from app.models.entities import Appointment, FollowUp, Notification
from app.models.lead import Lead
from app.models.user import User
from app.schemas.notification import NotificationListResponse, NotificationResponse


def _to_response(n: Notification) -> NotificationResponse:
    return NotificationResponse(
        id=n.id,
        agency_id=n.agency_id,
        user_id=n.user_id,
        title=n.title,
        message=n.message,
        category=n.category,
        priority=n.priority,
        link_url=n.link_url,
        is_read=n.is_read,
        created_at=n.created_at,
    )


def create_notification(
    db: Session,
    agency_id: int,
    title: str,
    message: str,
    category: str = "general",
    priority: str = "medium",
    user_id: Optional[int] = None,
    link_url: Optional[str] = None,
) -> NotificationResponse:
    notif = Notification(
        agency_id=agency_id,
        user_id=user_id,
        title=title,
        message=message,
        category=category,
        priority=priority,
        link_url=link_url,
        is_read=False,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return _to_response(notif)


def list_notifications(
    db: Session,
    agency_id: int,
    user_id: Optional[int] = None,
    unread_only: bool = False,
    limit: int = 50,
) -> NotificationListResponse:
    query = db.query(Notification).filter(Notification.agency_id == agency_id)

    if user_id is not None:
        # Match user-specific or agency-wide notifications
        query = query.filter(or_(Notification.user_id == user_id, Notification.user_id.is_(None)))

    all_notifications = query.all()
    unread_count = sum(1 for n in all_notifications if not n.is_read)

    if unread_only:
        query = query.filter(Notification.is_read == False)

    items = query.order_by(Notification.created_at.desc()).limit(limit).all()

    return NotificationListResponse(
        items=[_to_response(n) for n in items],
        unread_count=unread_count,
        total=len(items),
    )


def mark_as_read(db: Session, agency_id: int, notification_id: int) -> NotificationResponse:
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.agency_id == agency_id)
        .first()
    )
    if not notif:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Notification with ID {notification_id} not found.",
        )
    notif.is_read = True
    db.commit()
    db.refresh(notif)
    return _to_response(notif)


def mark_all_as_read(db: Session, agency_id: int, user_id: Optional[int] = None) -> int:
    query = db.query(Notification).filter(
        Notification.agency_id == agency_id,
        Notification.is_read == False,
    )
    if user_id is not None:
        query = query.filter(or_(Notification.user_id == user_id, Notification.user_id.is_(None)))

    updated = query.update({Notification.is_read: True}, synchronize_session=False)
    db.commit()
    return updated


def generate_upcoming_reminders(db: Session, agency_id: int) -> int:
    """Generate in-app notification alerts for follow-ups and appointments due today."""
    today_str = date.today().isoformat()
    created_count = 0

    # 1. Check Follow-ups scheduled today
    pending_followups = (
        db.query(FollowUp)
        .filter(
            FollowUp.agency_id == agency_id,
            FollowUp.scheduled_date == today_str,
            FollowUp.status == "pending",
        )
        .all()
    )

    for fu in pending_followups:
        expected_title = f"Reminder: Follow-up '{fu.title}' due today"
        existing = (
            db.query(Notification)
            .filter(
                Notification.agency_id == agency_id,
                Notification.title == expected_title,
            )
            .first()
        )
        if not existing:
            lead = db.query(Lead).filter(Lead.id == fu.lead_id).first()
            lead_name = (lead.full_name or lead.name) if lead else f"Lead #{fu.lead_id}"
            db.add(
                Notification(
                    agency_id=agency_id,
                    user_id=fu.assigned_rep_id,
                    title=expected_title,
                    message=f"Follow-up with {lead_name} scheduled at {fu.scheduled_time} ({fu.followup_type.capitalize()}).",
                    category="followup",
                    priority=fu.priority,
                    link_url=f"/followups?lead_id={fu.lead_id}",
                    is_read=False,
                )
            )
            created_count += 1

    # 2. Check Appointments / Site visits scheduled today
    today_appts = (
        db.query(Appointment)
        .filter(
            Appointment.agency_id == agency_id,
            Appointment.scheduled_date == today_str,
            Appointment.status.in_(["scheduled", "confirmed", "Confirmed"]),
        )
        .all()
    )

    for appt in today_appts:
        expected_title = f"Reminder: {appt.appointment_type.replace('_', ' ').title()} today at {appt.scheduled_time}"
        existing = (
            db.query(Notification)
            .filter(
                Notification.agency_id == agency_id,
                Notification.title == expected_title,
            )
            .first()
        )
        if not existing:
            lead = db.query(Lead).filter(Lead.id == appt.lead_id).first()
            lead_name = (lead.full_name or lead.name) if lead else f"Lead #{appt.lead_id}"
            db.add(
                Notification(
                    agency_id=agency_id,
                    user_id=appt.assigned_rep_id,
                    title=expected_title,
                    message=f"{appt.appointment_type.replace('_', ' ').title()} with {lead_name} at {appt.scheduled_time}. Location: {appt.location or 'Office/Site'}",
                    category="appointment",
                    priority="high",
                    link_url=f"/site-visits?lead_id={appt.lead_id}",
                    is_read=False,
                )
            )
            created_count += 1

    if created_count > 0:
        db.commit()

    return created_count
