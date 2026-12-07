from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.services import webhook_service

webhook_router = APIRouter(prefix="/api/webhooks", tags=["External Webhooks"])


@webhook_router.get("/whatsapp", response_class=PlainTextResponse)
def verify_whatsapp_webhook(
    hub_mode: Optional[str] = Query(default=None, alias="hub.mode"),
    hub_verify_token: Optional[str] = Query(default=None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(default=None, alias="hub.challenge"),
    db: Session = Depends(get_db),
) -> str:
    return webhook_service.verify_whatsapp_challenge(
        db=db,
        mode=hub_mode,
        token=hub_verify_token,
        challenge=hub_challenge,
    )


@webhook_router.post("/whatsapp")
async def receive_whatsapp_webhook(
    request: Request,
    x_hub_signature_256: Optional[str] = Header(default=None, alias="X-Hub-Signature-256"),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    raw_body = await request.body()
    return webhook_service.process_whatsapp_webhook(
        db=db,
        raw_body=raw_body,
        signature_header=x_hub_signature_256,
    )


@webhook_router.post("/email/{provider}")
async def receive_email_webhook(
    provider: str,
    request: Request,
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    raw_body = await request.body()
    return webhook_service.process_email_webhook(
        db=db,
        provider=provider,
        raw_body=raw_body,
    )
