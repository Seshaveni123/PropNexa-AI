from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database.session import get_db
from app.schemas.auth import UserResponse
from app.schemas.integration import (
    EmailConfigureRequest,
    GoogleCalendarConnectConfigRequest,
    IntegrationConnectionResponse,
    IntegrationTestRequest,
    IntegrationTestResponse,
    WhatsAppConnectRequest,
)
from app.services import auth_service, integration_service

integration_router = APIRouter(prefix="/api/integrations", tags=["External Integrations"])


@integration_router.get("", response_model=List[IntegrationConnectionResponse])
def list_integrations(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> List[IntegrationConnectionResponse]:
    return integration_service.list_integrations(
        db=db, agency_id=current_user.agency_id, user_id=current_user.id
    )


@integration_router.post("/whatsapp/connect", response_model=IntegrationConnectionResponse)
def connect_whatsapp(
    payload: WhatsAppConnectRequest,
    verify_live: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> IntegrationConnectionResponse:
    return integration_service.connect_whatsapp(
        db=db,
        agency_id=current_user.agency_id,
        payload=payload,
        user_id=current_user.id,
        verify_live=verify_live,
    )


@integration_router.post("/email/configure", response_model=IntegrationConnectionResponse)
def configure_email(
    payload: EmailConfigureRequest,
    verify_live: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> IntegrationConnectionResponse:
    return integration_service.configure_email(
        db=db,
        agency_id=current_user.agency_id,
        payload=payload,
        user_id=current_user.id,
        verify_live=verify_live,
    )


@integration_router.get("/google-calendar/connect")
def connect_google_calendar_get(
    calendar_id: str = Query(default="primary"),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> Dict[str, Any]:
    return integration_service.build_google_oauth_url(
        db=db,
        agency_id=current_user.agency_id,
        user_id=current_user.id,
        config_override=GoogleCalendarConnectConfigRequest(calendar_id=calendar_id),
    )


@integration_router.post("/google-calendar/connect")
def connect_google_calendar_post(
    payload: GoogleCalendarConnectConfigRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> Dict[str, Any]:
    if (payload.client_id or payload.client_secret) and current_user.role not in (
        "admin",
        "sales_manager",
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admin or Sales Manager can update Google OAuth client credentials.",
        )
    return integration_service.build_google_oauth_url(
        db=db,
        agency_id=current_user.agency_id,
        user_id=current_user.id,
        config_override=payload,
    )


@integration_router.get("/google-calendar/callback")
def google_calendar_callback(
    code: str = Query(...),
    state: str = Query(...),
    format: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    conn_resp = integration_service.handle_google_oauth_callback(
        db=db,
        code=code,
        state=state,
    )
    if format == "json":
        return conn_resp
    frontend_url = get_settings().frontend_base_url.rstrip("/")
    return RedirectResponse(url=f"{frontend_url}/integrations?google_calendar=connected")


@integration_router.post("/{provider}/test", response_model=IntegrationTestResponse)
def test_integration(
    provider: Literal["whatsapp", "email", "google_calendar"],
    payload: Optional[IntegrationTestRequest] = None,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> IntegrationTestResponse:
    if provider in ("whatsapp", "email") and current_user.role not in ("admin", "sales_manager"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admin or Sales Manager can test agency messaging integrations.",
        )
    return integration_service.test_integration(
        db=db,
        agency_id=current_user.agency_id,
        provider=provider,
        user_id=current_user.id,
        test_recipient=payload.test_recipient if payload else None,
    )


@integration_router.delete("/{provider}/disconnect", response_model=IntegrationConnectionResponse)
def disconnect_integration(
    provider: Literal["whatsapp", "email", "google_calendar"],
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> IntegrationConnectionResponse:
    if provider in ("whatsapp", "email") and current_user.role not in ("admin", "sales_manager"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Admin or Sales Manager can disconnect agency messaging integrations.",
        )
    return integration_service.disconnect_integration(
        db=db,
        agency_id=current_user.agency_id,
        provider=provider,
        user_id=current_user.id,
    )
