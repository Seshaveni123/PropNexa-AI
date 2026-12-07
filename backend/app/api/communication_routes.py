from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.schemas.auth import UserResponse
from app.schemas.integration import (
    CommunicationListResponse,
    CommunicationMessageResponse,
    CommunicationTemplateCreate,
    CommunicationTemplateResponse,
    SendEmailRequest,
    SendWhatsAppRequest,
)
from app.services import auth_service, communication_service

communication_router = APIRouter(prefix="/api/communications", tags=["Communications"])


@communication_router.get("", response_model=CommunicationListResponse)
def list_communications(
    channel: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    lead_id: Optional[int] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=250),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> CommunicationListResponse:
    return communication_service.list_communications(
        db=db,
        agency_id=current_user.agency_id,
        channel=channel,
        status_filter=status,
        lead_id=lead_id,
        search=search,
        limit=limit,
        offset=offset,
    )


@communication_router.get("/templates", response_model=List[CommunicationTemplateResponse])
def list_templates(
    channel: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> List[CommunicationTemplateResponse]:
    return communication_service.list_templates(
        db=db, agency_id=current_user.agency_id, channel=channel
    )


@communication_router.post("/templates", response_model=CommunicationTemplateResponse)
def create_template(
    payload: CommunicationTemplateCreate,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> CommunicationTemplateResponse:
    return communication_service.create_template(
        db=db, agency_id=current_user.agency_id, payload=payload
    )


@communication_router.get("/{message_id}", response_model=CommunicationMessageResponse)
def get_communication(
    message_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> CommunicationMessageResponse:
    return communication_service.get_communication(
        db=db, agency_id=current_user.agency_id, message_id=message_id
    )


@communication_router.post("/whatsapp/send", response_model=CommunicationMessageResponse)
def send_whatsapp(
    payload: SendWhatsAppRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> CommunicationMessageResponse:
    return communication_service.send_whatsapp_message(
        db=db,
        agency_id=current_user.agency_id,
        payload=payload,
        current_user_id=current_user.id,
    )


@communication_router.post("/email/send", response_model=CommunicationMessageResponse)
def send_email(
    payload: SendEmailRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> CommunicationMessageResponse:
    return communication_service.send_email_message(
        db=db,
        agency_id=current_user.agency_id,
        payload=payload,
        current_user_id=current_user.id,
    )


@communication_router.post("/{message_id}/retry", response_model=CommunicationMessageResponse)
def retry_or_approve_message(
    message_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager", "sales_rep")
    ),
) -> CommunicationMessageResponse:
    return communication_service.retry_or_approve_message(
        db=db,
        agency_id=current_user.agency_id,
        message_id=message_id,
        current_user_id=current_user.id,
    )
