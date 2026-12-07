from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.entities import Appointment
from app.models.lead import Lead, LeadActivity
from app.models.marketplace import SavedProperty
from app.models.property import Property
from app.models.user import User
from app.schemas.auth import UserResponse
from app.services import appointment_service, auth_service, marketplace_service, property_service

admin_router = APIRouter(prefix="/api/admin", tags=["Agency Admin Management"])


@admin_router.get("/overview")
def get_admin_overview(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> Dict[str, int]:
    agency_id = current_user.agency_id
    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    seven_days_ago = now_utc - timedelta(days=7)
    today_str = date.today().isoformat()

    total_properties = (
        db.query(func.count(Property.id)).filter(Property.agency_id == agency_id).scalar() or 0
    )
    published_properties = (
        db.query(func.count(Property.id))
        .filter(
            Property.agency_id == agency_id,
            Property.approval_status == "approved",
            Property.is_published == True,
        )
        .scalar()
        or 0
    )
    pending_property_approvals = (
        db.query(func.count(Property.id))
        .filter(
            Property.agency_id == agency_id,
            Property.approval_status.in_(["pending", "info_requested"]),
        )
        .scalar()
        or 0
    )
    submitted_for_sale = (
        db.query(func.count(Property.id))
        .filter(
            Property.agency_id == agency_id,
            Property.submission_source == "owner_submission",
            Property.listing_purpose == "buy",
        )
        .scalar()
        or 0
    )
    submitted_for_rent = (
        db.query(func.count(Property.id))
        .filter(
            Property.agency_id == agency_id,
            Property.submission_source == "owner_submission",
            Property.listing_purpose == "rent",
        )
        .scalar()
        or 0
    )

    total_registered_users = (
        db.query(func.count(User.id))
        .filter(User.agency_id == agency_id, User.role == "buyer")
        .scalar()
        or 0
    )
    new_users = (
        db.query(func.count(User.id))
        .filter(
            User.agency_id == agency_id,
            User.role == "buyer",
            User.created_at >= seven_days_ago,
        )
        .scalar()
        or 0
    )

    total_enquiries = (
        db.query(func.count(Lead.id)).filter(Lead.agency_id == agency_id).scalar() or 0
    )
    new_leads = (
        db.query(func.count(Lead.id))
        .filter(Lead.agency_id == agency_id, func.lower(Lead.lead_status) == "new")
        .scalar()
        or 0
    )
    hot_leads = (
        db.query(func.count(Lead.id))
        .filter(Lead.agency_id == agency_id, func.lower(Lead.lead_temperature) == "hot")
        .scalar()
        or 0
    )
    warm_leads = (
        db.query(func.count(Lead.id))
        .filter(Lead.agency_id == agency_id, func.lower(Lead.lead_temperature) == "warm")
        .scalar()
        or 0
    )
    cold_leads = (
        db.query(func.count(Lead.id))
        .filter(Lead.agency_id == agency_id, func.lower(Lead.lead_temperature) == "cold")
        .scalar()
        or 0
    )

    pending_bookings = (
        db.query(func.count(Appointment.id))
        .filter(
            Appointment.agency_id == agency_id,
            func.lower(Appointment.status) == "pending",
        )
        .scalar()
        or 0
    )
    upcoming_site_visits = (
        db.query(func.count(Appointment.id))
        .filter(
            Appointment.agency_id == agency_id,
            Appointment.scheduled_date >= today_str,
            Appointment.status.in_(appointment_service.ACTIVE_APPT_STATUSES),
        )
        .scalar()
        or 0
    )

    return {
        "total_properties": int(total_properties),
        "published_properties": int(published_properties),
        "pending_property_approvals": int(pending_property_approvals),
        "total_registered_users": int(total_registered_users),
        "new_users": int(new_users),
        "total_enquiries": int(total_enquiries),
        "new_leads": int(new_leads),
        "hot_leads": int(hot_leads),
        "warm_leads": int(warm_leads),
        "cold_leads": int(cold_leads),
        "pending_bookings": int(pending_bookings),
        "upcoming_site_visits": int(upcoming_site_visits),
        "submitted_for_sale": int(submitted_for_sale),
        "submitted_for_rent": int(submitted_for_rent),
    }


@admin_router.get("/customers")
def list_registered_customers(
    search: Optional[str] = Query(default=None, max_length=120),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> List[Dict[str, Any]]:
    agency_id = current_user.agency_id
    query = db.query(User).filter(User.agency_id == agency_id, User.role == "buyer")
    if search and search.strip():
        term = f"%{search.strip().lower()}%"
        query = query.filter(
            func.lower(User.name).like(term) | func.lower(User.email).like(term)
        )
    customers = query.order_by(User.created_at.desc()).all()

    results: List[Dict[str, Any]] = []
    for cust in customers:
        enquiries_count = (
            db.query(func.count(Lead.id))
            .filter(Lead.agency_id == agency_id, Lead.buyer_user_id == cust.id)
            .scalar()
            or 0
        )
        saved_count = (
            db.query(func.count(SavedProperty.id))
            .filter(SavedProperty.user_id == cust.id)
            .scalar()
            or 0
        )
        submissions_count = (
            db.query(func.count(Property.id))
            .filter(
                Property.agency_id == agency_id,
                Property.submitted_by_user_id == cust.id,
            )
            .scalar()
            or 0
        )
        bookings_count = (
            db.query(func.count(Appointment.id))
            .filter(
                Appointment.agency_id == agency_id,
                Appointment.buyer_user_id == cust.id,
            )
            .scalar()
            or 0
        )
        latest_lead_time = (
            db.query(func.max(Lead.updated_at))
            .filter(Lead.agency_id == agency_id, Lead.buyer_user_id == cust.id)
            .scalar()
        )
        results.append(
            {
                "id": cust.id,
                "name": cust.name,
                "email": cust.email,
                "role": "user",
                "registration_date": cust.created_at.isoformat(),
                "enquiries_count": int(enquiries_count),
                "saved_count": int(saved_count),
                "submissions_count": int(submissions_count),
                "bookings_count": int(bookings_count),
                "last_activity_at": (
                    latest_lead_time.isoformat()
                    if latest_lead_time
                    else cust.created_at.isoformat()
                ),
            }
        )
    return results


@admin_router.get("/customers/{user_id}")
def get_registered_customer_detail(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> Dict[str, Any]:
    agency_id = current_user.agency_id
    cust = (
        db.query(User)
        .filter(User.id == user_id, User.agency_id == agency_id, User.role == "buyer")
        .first()
    )
    if cust is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Registered user not found.",
        )

    cust_resp = UserResponse(
        id=cust.id,
        agency_id=agency_id,
        agency_name=current_user.agency_name,
        email=cust.email,
        name=cust.name,
        company=cust.company,
        role="buyer",
        created_at=cust.created_at,
    )

    saved_properties = marketplace_service.list_saved_properties(db, cust_resp)
    enquiries = marketplace_service.list_buyer_enquiries(db, cust_resp)
    bookings = marketplace_service.list_buyer_appointments(db, cust_resp)
    submissions = marketplace_service.list_buyer_submissions(db, cust_resp)

    lead_ids = [e.id for e in enquiries]
    activities: List[Dict[str, Any]] = []
    if lead_ids:
        act_rows = (
            db.query(LeadActivity)
            .filter(
                LeadActivity.agency_id == agency_id,
                LeadActivity.lead_id.in_(lead_ids),
            )
            .order_by(LeadActivity.created_at.desc())
            .limit(40)
            .all()
        )
        activities = [
            {
                "id": a.id,
                "lead_id": a.lead_id,
                "activity_type": a.activity_type,
                "title": a.title,
                "description": a.description,
                "created_at": a.created_at.isoformat(),
            }
            for a in act_rows
        ]

    return {
        "user": {
            "id": cust.id,
            "name": cust.name,
            "email": cust.email,
            "registration_date": cust.created_at.isoformat(),
        },
        "saved_properties": [p.model_dump(mode="json") for p in saved_properties],
        "enquiries": [e.model_dump(mode="json") for e in enquiries],
        "bookings": [b.model_dump(mode="json") for b in bookings],
        "submissions": [s.model_dump(mode="json") for s in submissions],
        "activities": activities,
    }
