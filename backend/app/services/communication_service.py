from datetime import datetime, timedelta, timezone
import json
from typing import Any, Dict, List, Optional
import uuid

from fastapi import HTTPException, status
import httpx
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.integrations.email_provider import EmailProviderError, send_email_via_provider, validate_email_address
from app.integrations.whatsapp_provider import WhatsAppCloudProvider, WhatsAppProviderError, normalize_phone_e164
from app.models.integration import CommunicationMessage, CommunicationTemplate, IntegrationConnection
from app.models.lead import Lead
from app.models.property import Property
from app.schemas.integration import (
    CommunicationListResponse,
    CommunicationMessageResponse,
    CommunicationTemplateCreate,
    CommunicationTemplateResponse,
    SendEmailRequest,
    SendWhatsAppRequest,
)
from app.services.crypto_service import decrypt_credentials
from app.services.integration_service import get_connection_record
from app.services.job_service import enqueue_job
from app.services.lead_service import record_activity


MAX_MANUAL_RETRIES = 5


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _safe_json_dict(raw: Optional[str]) -> Dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _template_to_response(tpl: CommunicationTemplate) -> CommunicationTemplateResponse:
    return CommunicationTemplateResponse(
        id=tpl.id,
        agency_id=tpl.agency_id,
        name=tpl.name,
        channel=tpl.channel,
        category=tpl.category,
        subject=tpl.subject,
        body=tpl.body,
        provider_template_name=tpl.provider_template_name,
        language_code=tpl.language_code,
        approval_status=tpl.approval_status,
        is_active=tpl.is_active,
        created_at=tpl.created_at,
    )


def _message_to_response(msg: CommunicationMessage) -> CommunicationMessageResponse:
    lead_name: Optional[str] = None
    if msg.lead:
        lead_name = msg.lead.full_name or msg.lead.name or f"Lead #{msg.lead.id}"
    sender_name: Optional[str] = None
    if msg.user:
        sender_name = msg.user.name

    return CommunicationMessageResponse(
        id=msg.id,
        agency_id=msg.agency_id,
        lead_id=msg.lead_id,
        lead_name=lead_name,
        user_id=msg.user_id,
        sender_name=sender_name,
        channel=msg.channel,
        direction=msg.direction,
        provider=msg.provider,
        recipient_address=msg.recipient_address,
        sender_address=msg.sender_address,
        subject=msg.subject,
        body=msg.body,
        template_name=msg.template_name,
        external_message_id=msg.external_message_id,
        status=msg.status,
        error_message=msg.error_message,
        retry_count=msg.retry_count,
        consent_verified=msg.consent_verified,
        sent_at=msg.sent_at,
        delivered_at=msg.delivered_at,
        read_at=msg.read_at,
        created_at=msg.created_at,
    )


def ensure_default_templates(db: Session, agency_id: int) -> List[CommunicationTemplate]:
    existing = (
        db.query(CommunicationTemplate)
        .filter(CommunicationTemplate.agency_id == agency_id)
        .order_by(CommunicationTemplate.id.asc())
        .all()
    )
    if existing:
        return existing

    defaults = [
        CommunicationTemplate(
            agency_id=agency_id,
            name="Buyer Welcome (WhatsApp)",
            channel="whatsapp",
            category="welcome",
            body="Hello {{lead_name}}, welcome to PropNexa! We received your property inquiry for {{city}}. Let us know when you would like curated options.",
            provider_template_name="propnexa_welcome",
            language_code="en",
            approval_status="approved",
            is_active=True,
        ),
        CommunicationTemplate(
            agency_id=agency_id,
            name="Site Visit Confirmation (WhatsApp)",
            channel="whatsapp",
            category="appointment_confirmation",
            body="Hi {{lead_name}}, your site visit for {{property_name}} is confirmed for {{scheduled_date}} at {{scheduled_time}}. Reply if you need directions.",
            provider_template_name="propnexa_site_visit_confirm",
            language_code="en",
            approval_status="approved",
            is_active=True,
        ),
        CommunicationTemplate(
            agency_id=agency_id,
            name="Follow-up Reminder (WhatsApp)",
            channel="whatsapp",
            category="followup_reminder",
            body="Hi {{lead_name}}, checking in regarding your {{city}} home search. Would you like to schedule a quick call or property tour this week?",
            provider_template_name="propnexa_followup_reminder",
            language_code="en",
            approval_status="approved",
            is_active=True,
        ),
        CommunicationTemplate(
            agency_id=agency_id,
            name="Buyer Welcome & Property Dossier (Email)",
            channel="email",
            category="welcome",
            subject="Welcome to PropNexa — Your Personalized Property Search",
            body="Dear {{lead_name}},\n\nThank you for connecting with our advisory team. Based on your preferences ({{city}} · {{locality}}), we are preparing curated property recommendations for you.\n\nWarm regards,\nPropNexa Advisory Team",
            approval_status="approved",
            is_active=True,
        ),
        CommunicationTemplate(
            agency_id=agency_id,
            name="Site Visit Confirmation (Email)",
            channel="email",
            category="appointment_confirmation",
            subject="Confirmed: Property Site Visit on {{scheduled_date}}",
            body="Dear {{lead_name}},\n\nYour property visit is confirmed:\n- Date: {{scheduled_date}}\n- Time: {{scheduled_time}}\n- Property / Location: {{property_name}}\n\nWe look forward to hosting you.\n\nBest regards,\nPropNexa Advisory Team",
            approval_status="approved",
            is_active=True,
        ),
        CommunicationTemplate(
            agency_id=agency_id,
            name="Appointment Rescheduled / Cancelled Notice (Email)",
            channel="email",
            category="reschedule",
            subject="Update on Your Scheduled Property Visit",
            body="Dear {{lead_name}},\n\nPlease note an update regarding your scheduled visit on {{scheduled_date}} at {{scheduled_time}} ({{status_label}}). Reach out anytime to pick a convenient slot.\n\nBest regards,\nPropNexa Advisory Team",
            approval_status="approved",
            is_active=True,
        ),
    ]
    db.add_all(defaults)
    db.commit()
    for tpl in defaults:
        db.refresh(tpl)
    return defaults


def list_templates(
    db: Session, agency_id: int, channel: Optional[str] = None
) -> List[CommunicationTemplateResponse]:
    ensure_default_templates(db, agency_id)
    query = db.query(CommunicationTemplate).filter(
        CommunicationTemplate.agency_id == agency_id,
        CommunicationTemplate.is_active == True,
    )
    if channel:
        query = query.filter(CommunicationTemplate.channel == channel)
    items = query.order_by(CommunicationTemplate.created_at.desc(), CommunicationTemplate.id.desc()).all()
    return [_template_to_response(t) for t in items]


def create_template(
    db: Session, agency_id: int, payload: CommunicationTemplateCreate
) -> CommunicationTemplateResponse:
    tpl = CommunicationTemplate(
        agency_id=agency_id,
        name=payload.name.strip(),
        channel=payload.channel,
        category=payload.category.strip() or "general",
        subject=payload.subject.strip() if payload.subject else None,
        body=payload.body.strip(),
        provider_template_name=(
            payload.provider_template_name.strip() if payload.provider_template_name else None
        ),
        language_code=payload.language_code.strip() or "en",
        approval_status=payload.approval_status,
        is_active=True,
    )
    db.add(tpl)
    db.commit()
    db.refresh(tpl)
    return _template_to_response(tpl)


def render_template_text(text: str, context: Dict[str, Any]) -> str:
    rendered = text
    for key, val in context.items():
        placeholder = "{{" + str(key) + "}}"
        rendered = rendered.replace(placeholder, str(val if val is not None else ""))
    return rendered


def list_communications(
    db: Session,
    agency_id: int,
    channel: Optional[str] = None,
    status_filter: Optional[str] = None,
    lead_id: Optional[int] = None,
    search: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    limit: int = 100,
    offset: int = 0,
) -> CommunicationListResponse:
    base_query = db.query(CommunicationMessage).filter(CommunicationMessage.agency_id == agency_id)

    all_agency_rows = base_query.all()
    whatsapp_count = sum(1 for r in all_agency_rows if r.channel == "whatsapp")
    email_count = sum(1 for r in all_agency_rows if r.channel == "email")
    failed_count = sum(
        1 for r in all_agency_rows if r.status in ("failed", "blocked_opt_out", "blocked_window")
    )
    pending_count = sum(1 for r in all_agency_rows if r.status in ("pending", "pending_review"))

    query = (
        db.query(CommunicationMessage)
        .options(joinedload(CommunicationMessage.lead), joinedload(CommunicationMessage.user))
        .filter(CommunicationMessage.agency_id == agency_id)
    )
    if channel:
        query = query.filter(CommunicationMessage.channel == channel)
    if status_filter:
        query = query.filter(CommunicationMessage.status == status_filter)
    if lead_id is not None:
        query = query.filter(CommunicationMessage.lead_id == lead_id)
    if date_from is not None:
        query = query.filter(CommunicationMessage.created_at >= _as_utc(date_from))
    if date_to is not None:
        query = query.filter(CommunicationMessage.created_at <= _as_utc(date_to))
    if search:
        term = f"%{search.strip()}%"
        query = query.outerjoin(Lead, CommunicationMessage.lead_id == Lead.id).filter(
            or_(
                CommunicationMessage.recipient_address.ilike(term),
                CommunicationMessage.subject.ilike(term),
                CommunicationMessage.body.ilike(term),
                Lead.full_name.ilike(term),
                Lead.name.ilike(term),
            )
        )

    total = query.count()
    items = (
        query.order_by(CommunicationMessage.created_at.desc(), CommunicationMessage.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )

    return CommunicationListResponse(
        items=[_message_to_response(m) for m in items],
        total=total,
        whatsapp_count=whatsapp_count,
        email_count=email_count,
        failed_count=failed_count,
        pending_count=pending_count,
    )


def get_communication(
    db: Session, agency_id: int, message_id: int
) -> CommunicationMessageResponse:
    msg = (
        db.query(CommunicationMessage)
        .options(joinedload(CommunicationMessage.lead), joinedload(CommunicationMessage.user))
        .filter(
            CommunicationMessage.id == message_id,
            CommunicationMessage.agency_id == agency_id,
        )
        .first()
    )
    if not msg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Communication message #{message_id} not found.",
        )
    return _message_to_response(msg)


def _build_render_context(
    db: Session,
    lead: Optional[Lead],
    property_id: Optional[int],
    extra: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    ctx: Dict[str, Any] = {
        "lead_name": "there",
        "city": "your preferred city",
        "locality": "your preferred locality",
        "property_name": "our featured property",
        "scheduled_date": "",
        "scheduled_time": "",
        "status_label": "",
    }
    if lead:
        ctx["lead_name"] = lead.full_name or lead.name or "there"
        if lead.preferred_city:
            ctx["city"] = lead.preferred_city
        if lead.preferred_locality:
            ctx["locality"] = lead.preferred_locality
    if property_id:
        prop = db.query(Property).filter(Property.id == property_id).first()
        if prop:
            ctx["property_name"] = prop.property_title
            if prop.city:
                ctx["city"] = prop.city
            if prop.locality:
                ctx["locality"] = prop.locality
    if extra:
        ctx.update(extra)
    return ctx


def _is_within_whatsapp_24h_window(lead: Optional[Lead]) -> bool:
    if not lead or not lead.last_inbound_whatsapp_at:
        return False
    last_in = _as_utc(lead.last_inbound_whatsapp_at)
    if not last_in:
        return False
    return (_utcnow() - last_in) <= timedelta(hours=24)


def send_whatsapp_message(
    db: Session,
    agency_id: int,
    payload: SendWhatsAppRequest,
    current_user_id: Optional[int] = None,
    http_client: Optional[httpx.Client] = None,
    status_override: Optional[str] = None,
    context_extra: Optional[Dict[str, Any]] = None,
) -> CommunicationMessageResponse:
    if payload.idempotency_key:
        existing = (
            db.query(CommunicationMessage)
            .options(joinedload(CommunicationMessage.lead), joinedload(CommunicationMessage.user))
            .filter(
                CommunicationMessage.agency_id == agency_id,
                CommunicationMessage.idempotency_key == payload.idempotency_key,
            )
            .first()
        )
        if existing:
            return _message_to_response(existing)

    lead: Optional[Lead] = None
    if payload.lead_id is not None:
        lead = (
            db.query(Lead)
            .filter(Lead.id == payload.lead_id, Lead.agency_id == agency_id)
            .first()
        )
        if not lead:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Lead #{payload.lead_id} not found in this agency.",
            )

    raw_phone = payload.to_phone or (
        (lead.whatsapp_number or lead.phone_number or lead.phone) if lead else None
    )
    if not raw_phone:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A recipient WhatsApp phone number is required.",
        )
    normalized_phone = normalize_phone_e164(raw_phone)
    if len(normalized_phone.replace("+", "")) < 7:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid WhatsApp phone number.",
        )

    template: Optional[CommunicationTemplate] = None
    if payload.template_id is not None:
        template = (
            db.query(CommunicationTemplate)
            .filter(
                CommunicationTemplate.id == payload.template_id,
                CommunicationTemplate.agency_id == agency_id,
                CommunicationTemplate.channel == "whatsapp",
            )
            .first()
        )
        if not template:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"WhatsApp template #{payload.template_id} not found.",
            )

    render_ctx = _build_render_context(db, lead, payload.property_id, context_extra)
    resolved_body = payload.body
    if not resolved_body and template:
        resolved_body = render_template_text(template.body, render_ctx)
    resolved_template_name = payload.template_name or (
        template.provider_template_name or template.name if template else None
    )
    if payload.message_type == "template" and not resolved_template_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Template name or template_id is required for WhatsApp template messages.",
        )
    if payload.message_type == "text" and not (resolved_body and resolved_body.strip()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Message body is required for WhatsApp text messages.",
        )
    if not resolved_body:
        resolved_body = f"[Template: {resolved_template_name}]"

    conn = get_connection_record(db, agency_id, "whatsapp")
    sender_address = _safe_json_dict(conn.config_json).get("business_phone") if conn else None

    # Enforce buyer consent & opt-out
    if lead and (lead.opted_out or not lead.whatsapp_opt_in):
        blocked = CommunicationMessage(
            agency_id=agency_id,
            lead_id=lead.id,
            user_id=current_user_id,
            template_id=template.id if template else None,
            channel="whatsapp",
            direction="outbound",
            provider="whatsapp",
            recipient_address=normalized_phone,
            sender_address=sender_address,
            body=resolved_body,
            template_name=resolved_template_name,
            idempotency_key=payload.idempotency_key,
            status="blocked_opt_out",
            error_message="Recipient opted out or has not consented to WhatsApp messages.",
            consent_verified=False,
        )
        db.add(blocked)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Recipient opted out or has not opted in to WhatsApp messages.",
        )

    # Enforce WhatsApp 24-hour customer service window for free-form text messages
    if payload.message_type == "text" and not _is_within_whatsapp_24h_window(lead):
        blocked_win = CommunicationMessage(
            agency_id=agency_id,
            lead_id=lead.id if lead else None,
            user_id=current_user_id,
            template_id=template.id if template else None,
            channel="whatsapp",
            direction="outbound",
            provider="whatsapp",
            recipient_address=normalized_phone,
            sender_address=sender_address,
            body=resolved_body,
            idempotency_key=payload.idempotency_key,
            status="blocked_window",
            error_message="Free-form WhatsApp text messages require an inbound message within the last 24 hours. Use an approved template message instead.",
            consent_verified=True,
        )
        db.add(blocked_win)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="WhatsApp 24-hour customer care window has expired or not started. Send an approved template message instead.",
        )

    # Rep review queue (draft pending approval)
    if status_override == "pending_review":
        draft = CommunicationMessage(
            agency_id=agency_id,
            lead_id=lead.id if lead else None,
            user_id=current_user_id,
            template_id=template.id if template else None,
            channel="whatsapp",
            direction="outbound",
            provider="whatsapp",
            recipient_address=normalized_phone,
            sender_address=sender_address,
            body=resolved_body,
            template_name=resolved_template_name,
            idempotency_key=payload.idempotency_key,
            status="pending_review",
            consent_verified=True,
        )
        db.add(draft)
        db.commit()
        db.refresh(draft)
        return get_communication(db, agency_id, draft.id)

    if not conn or conn.status != "connected":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="WhatsApp Business Cloud API is not connected for this agency.",
        )

    msg = CommunicationMessage(
        agency_id=agency_id,
        lead_id=lead.id if lead else None,
        user_id=current_user_id,
        template_id=template.id if template else None,
        channel="whatsapp",
        direction="outbound",
        provider="whatsapp",
        recipient_address=normalized_phone,
        sender_address=sender_address,
        body=resolved_body,
        template_name=resolved_template_name,
        idempotency_key=payload.idempotency_key or f"wa_{uuid.uuid4().hex}",
        status="pending",
        consent_verified=True,
    )
    db.add(msg)
    db.flush()

    _dispatch_whatsapp_record(
        db=db,
        msg=msg,
        conn=conn,
        message_type=payload.message_type,
        template_params=payload.template_params,
        language_code=template.language_code if template else "en",
        current_user_id=current_user_id,
        http_client=http_client,
    )
    return get_communication(db, agency_id, msg.id)


def _dispatch_whatsapp_record(
    db: Session,
    msg: CommunicationMessage,
    conn: IntegrationConnection,
    message_type: str = "template",
    template_params: Optional[List[str]] = None,
    language_code: str = "en",
    current_user_id: Optional[int] = None,
    http_client: Optional[httpx.Client] = None,
) -> None:
    config = _safe_json_dict(conn.config_json)
    creds = decrypt_credentials(conn.encrypted_credentials)
    phone_number_id = str(config.get("phone_number_id") or "")
    access_token = str(creds.get("access_token") or "")

    provider = WhatsAppCloudProvider(http_client=http_client)
    try:
        if not phone_number_id or not access_token:
            raise WhatsAppProviderError("Missing WhatsApp phone_number_id or access_token.")
        if message_type == "template" and msg.template_name:
            res = provider.send_template_message(
                phone_number_id=phone_number_id,
                access_token=access_token,
                to_phone=msg.recipient_address,
                template_name=msg.template_name,
                language_code=language_code,
                body_params=template_params,
            )
        else:
            res = provider.send_text_message(
                phone_number_id=phone_number_id,
                access_token=access_token,
                to_phone=msg.recipient_address,
                text=msg.body,
            )

        msg.status = res.get("status") or "accepted_by_provider"
        msg.external_message_id = res.get("external_message_id")
        msg.sent_at = _utcnow()
        msg.error_message = None

        if msg.lead_id:
            record_activity(
                db=db,
                agency_id=msg.agency_id,
                lead_id=msg.lead_id,
                activity_type="whatsapp_sent",
                title=f"WhatsApp sent to {msg.recipient_address}",
                description=msg.body[:240],
                user_id=current_user_id,
                details={
                    "message_id": msg.id,
                    "external_message_id": msg.external_message_id,
                    "status": msg.status,
                    "template_name": msg.template_name,
                },
            )
        db.commit()
    except Exception as exc:
        msg.status = "failed"
        msg.error_message = str(exc)
        if msg.lead_id:
            record_activity(
                db=db,
                agency_id=msg.agency_id,
                lead_id=msg.lead_id,
                activity_type="whatsapp_failed",
                title=f"WhatsApp send failed ({msg.recipient_address})",
                description=str(exc)[:240],
                user_id=current_user_id,
                details={"message_id": msg.id, "error": str(exc)},
            )
        enqueue_job(
            db=db,
            agency_id=msg.agency_id,
            job_type="retry_communication",
            payload={"message_id": msg.id},
            idempotency_key=f"retry_comm_{msg.id}_attempt_{msg.retry_count + 1}",
            commit=False,
        )
        db.commit()


def send_email_message(
    db: Session,
    agency_id: int,
    payload: SendEmailRequest,
    current_user_id: Optional[int] = None,
    http_client: Optional[httpx.Client] = None,
    status_override: Optional[str] = None,
    context_extra: Optional[Dict[str, Any]] = None,
) -> CommunicationMessageResponse:
    if payload.idempotency_key:
        existing = (
            db.query(CommunicationMessage)
            .options(joinedload(CommunicationMessage.lead), joinedload(CommunicationMessage.user))
            .filter(
                CommunicationMessage.agency_id == agency_id,
                CommunicationMessage.idempotency_key == payload.idempotency_key,
            )
            .first()
        )
        if existing:
            return _message_to_response(existing)

    lead: Optional[Lead] = None
    if payload.lead_id is not None:
        lead = (
            db.query(Lead)
            .filter(Lead.id == payload.lead_id, Lead.agency_id == agency_id)
            .first()
        )
        if not lead:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Lead #{payload.lead_id} not found in this agency.",
            )

    recipient_email = (payload.to_email or (lead.email if lead else "") or "").strip()
    if not validate_email_address(recipient_email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A valid recipient email address is required.",
        )

    template: Optional[CommunicationTemplate] = None
    if payload.template_id is not None:
        template = (
            db.query(CommunicationTemplate)
            .filter(
                CommunicationTemplate.id == payload.template_id,
                CommunicationTemplate.agency_id == agency_id,
                CommunicationTemplate.channel == "email",
            )
            .first()
        )

    render_ctx = _build_render_context(db, lead, payload.property_id, context_extra)
    rendered_subject = render_template_text(payload.subject, render_ctx)
    rendered_body = render_template_text(payload.body, render_ctx)

    conn = get_connection_record(db, agency_id, "email")
    conn_config = _safe_json_dict(conn.config_json) if conn else {}
    provider_type = str(conn_config.get("provider_type") or "smtp")
    sender_address = conn_config.get("sender_email")

    if lead and (lead.opted_out or not lead.email_opt_in):
        blocked = CommunicationMessage(
            agency_id=agency_id,
            lead_id=lead.id,
            user_id=current_user_id,
            template_id=template.id if template else None,
            channel="email",
            direction="outbound",
            provider=provider_type,
            recipient_address=recipient_email,
            sender_address=sender_address,
            subject=rendered_subject,
            body=rendered_body,
            idempotency_key=payload.idempotency_key,
            status="blocked_opt_out",
            error_message="Recipient opted out or has not consented to email communications.",
            consent_verified=False,
        )
        db.add(blocked)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Recipient opted out or has not opted in to email communications.",
        )

    if status_override == "pending_review":
        draft = CommunicationMessage(
            agency_id=agency_id,
            lead_id=lead.id if lead else None,
            user_id=current_user_id,
            template_id=template.id if template else None,
            channel="email",
            direction="outbound",
            provider=provider_type,
            recipient_address=recipient_email,
            sender_address=sender_address,
            subject=rendered_subject,
            body=rendered_body,
            template_name=template.name if template else None,
            idempotency_key=payload.idempotency_key,
            status="pending_review",
            consent_verified=True,
        )
        db.add(draft)
        db.commit()
        db.refresh(draft)
        return get_communication(db, agency_id, draft.id)

    if not conn or conn.status != "connected":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email integration is not configured/connected for this agency.",
        )

    msg = CommunicationMessage(
        agency_id=agency_id,
        lead_id=lead.id if lead else None,
        user_id=current_user_id,
        template_id=template.id if template else None,
        channel="email",
        direction="outbound",
        provider=provider_type,
        recipient_address=recipient_email,
        sender_address=sender_address,
        subject=rendered_subject,
        body=rendered_body,
        template_name=template.name if template else None,
        idempotency_key=payload.idempotency_key or f"email_{uuid.uuid4().hex}",
        status="pending",
        consent_verified=True,
    )
    db.add(msg)
    db.flush()

    _dispatch_email_record(
        db=db,
        msg=msg,
        conn=conn,
        current_user_id=current_user_id,
        http_client=http_client,
    )
    return get_communication(db, agency_id, msg.id)


def _dispatch_email_record(
    db: Session,
    msg: CommunicationMessage,
    conn: IntegrationConnection,
    current_user_id: Optional[int] = None,
    http_client: Optional[httpx.Client] = None,
) -> None:
    config = _safe_json_dict(conn.config_json)
    creds = decrypt_credentials(conn.encrypted_credentials)
    provider_type = str(config.get("provider_type") or msg.provider or "smtp")

    try:
        res = send_email_via_provider(
            provider_type=provider_type,
            config=config,
            credentials=creds,
            to_email=msg.recipient_address,
            subject=msg.subject or "PropNexa Update",
            body=msg.body,
            http_client=http_client,
        )
        msg.status = res.get("status") or "sent"
        msg.external_message_id = res.get("external_message_id")
        msg.sent_at = _utcnow()
        msg.error_message = None

        if msg.lead_id:
            record_activity(
                db=db,
                agency_id=msg.agency_id,
                lead_id=msg.lead_id,
                activity_type="email_sent",
                title=f"Email sent: {msg.subject or 'Update'}",
                description=f"To: {msg.recipient_address}",
                user_id=current_user_id,
                details={
                    "message_id": msg.id,
                    "provider": provider_type,
                    "external_message_id": msg.external_message_id,
                    "status": msg.status,
                },
            )
        db.commit()
    except Exception as exc:
        msg.status = "failed"
        msg.error_message = str(exc)
        if msg.lead_id:
            record_activity(
                db=db,
                agency_id=msg.agency_id,
                lead_id=msg.lead_id,
                activity_type="email_failed",
                title=f"Email failed ({msg.recipient_address})",
                description=str(exc)[:240],
                user_id=current_user_id,
                details={"message_id": msg.id, "error": str(exc)},
            )
        enqueue_job(
            db=db,
            agency_id=msg.agency_id,
            job_type="retry_communication",
            payload={"message_id": msg.id},
            idempotency_key=f"retry_comm_{msg.id}_attempt_{msg.retry_count + 1}",
            commit=False,
        )
        db.commit()


def retry_or_approve_message(
    db: Session,
    agency_id: int,
    message_id: int,
    current_user_id: Optional[int] = None,
    http_client: Optional[httpx.Client] = None,
) -> CommunicationMessageResponse:
    msg = (
        db.query(CommunicationMessage)
        .filter(
            CommunicationMessage.id == message_id,
            CommunicationMessage.agency_id == agency_id,
        )
        .first()
    )
    if not msg:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Communication message #{message_id} not found.",
        )

    if msg.status not in ("failed", "pending", "pending_review"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Message in status '{msg.status}' cannot be retried or approved.",
        )

    if msg.status == "failed":
        if msg.retry_count >= MAX_MANUAL_RETRIES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Maximum retry attempts reached for this message.",
            )
        msg.retry_count += 1

    # Re-verify buyer consent before re-dispatching
    if msg.lead_id:
        lead = db.query(Lead).filter(Lead.id == msg.lead_id, Lead.agency_id == agency_id).first()
        if lead and (
            lead.opted_out
            or (msg.channel == "whatsapp" and not lead.whatsapp_opt_in)
            or (msg.channel == "email" and not lead.email_opt_in)
        ):
            msg.status = "blocked_opt_out"
            msg.consent_verified = False
            msg.error_message = "Recipient opted out prior to retry/approval."
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Recipient has opted out or revoked consent.",
            )

    if msg.channel == "whatsapp":
        conn = get_connection_record(db, agency_id, "whatsapp")
        if not conn or conn.status != "connected":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="WhatsApp integration is not connected.",
            )
        msg_type = "template" if msg.template_name else "text"
        _dispatch_whatsapp_record(
            db=db,
            msg=msg,
            conn=conn,
            message_type=msg_type,
            current_user_id=current_user_id,
            http_client=http_client,
        )
    elif msg.channel == "email":
        conn = get_connection_record(db, agency_id, "email")
        if not conn or conn.status != "connected":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email integration is not connected.",
            )
        _dispatch_email_record(
            db=db,
            msg=msg,
            conn=conn,
            current_user_id=current_user_id,
            http_client=http_client,
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported channel '{msg.channel}'.",
        )

    return get_communication(db, agency_id, msg.id)
