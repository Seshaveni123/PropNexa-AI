from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.auth import UserResponse
from app.schemas.integration import (
    CalendarSyncRequest,
    CalendarSyncStatusResponse,
    IntegrationConnectionResponse,
)
from app.services import auth_service, calendar_sync_service, integration_service

calendar_router = APIRouter(prefix="/api/calendar", tags=["Google Calendar Sync"])


@calendar_router.get("/status", response_model=CalendarSyncStatusResponse)
def get_calendar_status(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> CalendarSyncStatusResponse:
    return calendar_sync_service.get_calendar_status(
        db=db, agency_id=current_user.agency_id, user_id=current_user.id
    )


@calendar_router.post("/sync")
def sync_calendar(
    payload: Optional[CalendarSyncRequest] = None,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> Dict[str, Any]:
    return calendar_sync_service.sync_agency_appointments(
        db=db,
        agency_id=current_user.agency_id,
        user_id=current_user.id,
        appointment_id=payload.appointment_id if payload else None,
        calendar_id=payload.calendar_id if payload else None,
    )


@calendar_router.post("/disconnect", response_model=IntegrationConnectionResponse)
def disconnect_calendar(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> IntegrationConnectionResponse:
    return integration_service.disconnect_integration(
        db=db,
        agency_id=current_user.agency_id,
        provider="google_calendar",
        user_id=current_user.id,
    )
