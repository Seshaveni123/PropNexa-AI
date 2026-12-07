from datetime import datetime, timezone
import hashlib
import json
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.integrations.whatsapp_provider import WhatsAppCloudProvider, normalize_phone_e164
from app.models.integration import CommunicationMessage, IntegrationConnection, WebhookEvent
from app.models.lead import Lead
from app.services.crypto_service import decrypt_credentials
from app.services.lead_service import record_activity


OPT_OUT_KEYWORDS = {"stop", "unsubscribe", "opt out", "opt-out", "optout", "stopall"}
OPT_IN_KEYWORDS = {"start", "subscribe", "opt in", "opt-in"}


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _safe_json_dict(raw: Optional[str]) -> Dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _phone_digits(value: Optional[str]) -> str:
    if not value:
        return ""
    return "".join(ch for ch in str(value) if ch.isdigit())


def _match_lead_by_phone(db: Session, agency_id: int, from_phone: str) -> Optional[Lead]:
    target_digits = _phone_digits(from_phone)
    if len(target_digits) < 7:
        return None
    tail10 = target_digits[-10:] if len(target_digits) >= 10 else target_digits

    leads = db.query(Lead).filter(Lead.agency_id == agency_id).all()
    for lead in leads:
        for candidate in (lead.whatsapp_number, lead.phone_number, lead.phone):
            cand_digits = _phone_digits(candidate)
            if not cand_digits:
                continue
            if cand_digits == target_digits or (len(cand_digits) >= 10 and cand_digits[-10:] == tail10):
                return lead
    return None


def verify_whatsapp_challenge(
    db: Session,
    mode: Optional[str],
    token: Optional[str],
    challenge: Optional[str],
) -> str:
    if mode != "subscribe" or not token or not challenge:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid WhatsApp webhook verification parameters.",
        )

    settings_token = get_settings().whatsapp_verify_token
    if settings_token and token == settings_token:
        return challenge

    conns = (
        db.query(IntegrationConnection)
        .filter(IntegrationConnection.provider == "whatsapp")
        .all()
    )
    for conn in conns:
        cfg = _safe_json_dict(conn.config_json)
        if cfg.get("verify_token") and cfg.get("verify_token") == token:
            return challenge

    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="WhatsApp webhook verify token mismatch.",
    )


def _resolve_whatsapp_connection_by_phone_id(
    db: Session, phone_number_id: Optional[str]
) -> Optional[IntegrationConnection]:
    if not phone_number_id:
        return None
    conns = (
        db.query(IntegrationConnection)
        .filter(IntegrationConnection.provider == "whatsapp")
        .all()
    )
    for conn in conns:
        cfg = _safe_json_dict(conn.config_json)
        if str(cfg.get("phone_number_id") or "") == str(phone_number_id):
            return conn
    return None


def process_whatsapp_webhook(
    db: Session,
    raw_body: bytes,
    signature_header: Optional[str] = None,
) -> Dict[str, Any]:
    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed JSON webhook payload.",
        )

    entries = payload.get("entry") or []
    first_phone_id: Optional[str] = None
    for entry in entries:
        for change in entry.get("changes") or []:
            val = change.get("value") or {}
            meta = val.get("metadata") or {}
            if meta.get("phone_number_id"):
                first_phone_id = str(meta["phone_number_id"])
                break
        if first_phone_id:
            break

    conn = _resolve_whatsapp_connection_by_phone_id(db, first_phone_id)
    agency_id = conn.agency_id if conn else None

    creds = decrypt_credentials(conn.encrypted_credentials) if conn else {}
    app_secret = creds.get("app_secret")
    signature_valid = True
    if app_secret:
        signature_valid = WhatsAppCloudProvider.verify_webhook_signature(
            raw_body=raw_body,
            signature_header=signature_header,
            app_secret=app_secret,
        )

    payload_hash = hashlib.sha256(raw_body).hexdigest()
    event_key = f"wa:{agency_id or 'unknown'}:{payload_hash}"

    if not signature_valid:
        existing_bad = db.query(WebhookEvent).filter(WebhookEvent.event_key == event_key).first()
        if not existing_bad:
            db.add(
                WebhookEvent(
                    agency_id=agency_id,
                    provider="whatsapp",
                    event_key=event_key,
                    signature_valid=False,
                    payload_json=raw_body.decode("utf-8", errors="replace"),
                    processed_status="rejected_signature",
                    error_message="Invalid X-Hub-Signature-256 header.",
                    processed_at=_utcnow(),
                )
            )
            db.commit()
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid WhatsApp webhook signature.",
        )

    # Replay deduplication
    existing_event = db.query(WebhookEvent).filter(WebhookEvent.event_key == event_key).first()
    if existing_event and existing_event.processed_status == "processed":
        return {"status": "duplicate_ignored", "inbound_processed": 0, "statuses_updated": 0}

    webhook_row = existing_event or WebhookEvent(
        agency_id=agency_id,
        provider="whatsapp",
        event_key=event_key,
        signature_valid=True,
        payload_json=raw_body.decode("utf-8", errors="replace"),
        processed_status="received",
    )
    if not existing_event:
        db.add(webhook_row)
        db.flush()

    inbound_count = 0
    status_count = 0

    for entry in entries:
        for change in entry.get("changes") or []:
            val = change.get("value") or {}
            meta = val.get("metadata") or {}
            pn_id = str(meta.get("phone_number_id") or "")
            local_conn = _resolve_whatsapp_connection_by_phone_id(db, pn_id) or conn
            if not local_conn:
                continue
            local_agency_id = local_conn.agency_id
            local_cfg = _safe_json_dict(local_conn.config_json)
            business_phone = local_cfg.get("business_phone")

            # Process inbound buyer messages
            for m in val.get("messages") or []:
                ext_id = m.get("id")
                if ext_id:
                    dup_msg = (
                        db.query(CommunicationMessage)
                        .filter(
                            CommunicationMessage.agency_id == local_agency_id,
                            CommunicationMessage.external_message_id == ext_id,
                        )
                        .first()
                    )
                    if dup_msg:
                        continue

                raw_from = str(m.get("from") or "")
                norm_from = normalize_phone_e164(raw_from) if raw_from else ""
                text_body = (
                    (m.get("text") or {}).get("body")
                    or ((m.get("button") or {}).get("text"))
                    or f"[{m.get('type', 'message')} received]"
                )

                lead = _match_lead_by_phone(db, local_agency_id, norm_from)
                now = _utcnow()
                if lead:
                    lead.last_inbound_whatsapp_at = now
                    normalized_kw = text_body.strip().lower()
                    if normalized_kw in OPT_OUT_KEYWORDS:
                        lead.opted_out = True
                        lead.whatsapp_opt_in = False
                        lead.opted_out_reason = f"Inbound WhatsApp keyword: {text_body.strip()[:40]}"
                        record_activity(
                            db=db,
                            agency_id=local_agency_id,
                            lead_id=lead.id,
                            activity_type="whatsapp_opt_out",
                            title="Buyer opted out via WhatsApp",
                            description=f"Keyword received: '{text_body.strip()}'",
                            details={"from": norm_from, "external_message_id": ext_id},
                        )
                    elif normalized_kw in OPT_IN_KEYWORDS:
                        lead.opted_out = False
                        lead.whatsapp_opt_in = True
                        lead.opted_out_reason = None
                    else:
                        record_activity(
                            db=db,
                            agency_id=local_agency_id,
                            lead_id=lead.id,
                            activity_type="whatsapp_received",
                            title=f"WhatsApp reply from {norm_from}",
                            description=text_body[:240],
                            details={"from": norm_from, "external_message_id": ext_id},
                        )

                inbound_msg = CommunicationMessage(
                    agency_id=local_agency_id,
                    lead_id=lead.id if lead else None,
                    channel="whatsapp",
                    direction="inbound",
                    provider="whatsapp",
                    recipient_address=business_phone or pn_id,
                    sender_address=norm_from or raw_from,
                    body=text_body,
                    external_message_id=ext_id,
                    status="received",
                    consent_verified=True,
                    delivered_at=now,
                )
                db.add(inbound_msg)
                inbound_count += 1

            # Process delivery/read/failed status callbacks
            for s in val.get("statuses") or []:
                wamid = s.get("id")
                wa_status = (s.get("status") or "").lower()
                if not wamid or not wa_status:
                    continue
                msg = (
                    db.query(CommunicationMessage)
                    .filter(
                        CommunicationMessage.agency_id == local_agency_id,
                        CommunicationMessage.external_message_id == wamid,
                    )
                    .first()
                )
                if not msg:
                    continue

                now = _utcnow()
                status_rank = {"accepted_by_provider": 1, "sent": 2, "delivered": 3, "read": 4}
                if wa_status == "failed":
                    msg.status = "failed"
                    errs = s.get("errors") or []
                    if errs and isinstance(errs, list):
                        msg.error_message = errs[0].get("title") or errs[0].get("message") or str(errs[0])
                    else:
                        msg.error_message = "Provider reported WhatsApp delivery failure."
                elif status_rank.get(wa_status, 0) >= status_rank.get(msg.status, 0):
                    msg.status = wa_status
                    if wa_status == "sent" and not msg.sent_at:
                        msg.sent_at = now
                    elif wa_status == "delivered":
                        msg.delivered_at = msg.delivered_at or now
                    elif wa_status == "read":
                        msg.delivered_at = msg.delivered_at or now
                        msg.read_at = msg.read_at or now
                status_count += 1

    webhook_row.processed_status = "processed"
    webhook_row.processed_at = _utcnow()
    db.commit()
    return {
        "status": "processed",
        "inbound_processed": inbound_count,
        "statuses_updated": status_count,
    }


def process_email_webhook(
    db: Session,
    provider: str,
    raw_body: bytes,
) -> Dict[str, Any]:
    try:
        parsed = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Malformed email webhook payload.",
        )

    payload_hash = hashlib.sha256(raw_body).hexdigest()
    event_key = f"email:{provider}:{payload_hash}"
    existing = db.query(WebhookEvent).filter(WebhookEvent.event_key == event_key).first()
    if existing and existing.processed_status == "processed":
        return {"status": "duplicate_ignored", "updated": 0}

    webhook_row = existing or WebhookEvent(
        provider=f"email_{provider}",
        event_key=event_key,
        signature_valid=True,
        payload_json=raw_body.decode("utf-8", errors="replace"),
        processed_status="received",
    )
    if not existing:
        db.add(webhook_row)
        db.flush()

    events: List[Dict[str, Any]] = parsed if isinstance(parsed, list) else [parsed]
    updated = 0
    now = _utcnow()

    for ev in events:
        if not isinstance(ev, dict):
            continue
        ev_type = str(ev.get("event") or ev.get("type") or "").lower()
        data = ev.get("data") if isinstance(ev.get("data"), dict) else {}
        ext_id = ev.get("sg_message_id") or ev.get("message_id") or data.get("email_id") or data.get("id")
        if not ext_id:
            continue

        msg = (
            db.query(CommunicationMessage)
            .filter(
                CommunicationMessage.channel == "email",
                CommunicationMessage.external_message_id == str(ext_id),
            )
            .first()
        )
        if not msg:
            continue

        if "delivered" in ev_type:
            msg.status = "delivered"
            msg.delivered_at = msg.delivered_at or now
            updated += 1
        elif "open" in ev_type:
            msg.status = "read"
            msg.delivered_at = msg.delivered_at or now
            msg.read_at = msg.read_at or now
            updated += 1
        elif any(k in ev_type for k in ("bounce", "dropped", "failed", "complained")):
            msg.status = "failed"
            msg.error_message = ev.get("reason") or f"Email provider reported: {ev_type}"
            if msg.lead_id:
                record_activity(
                    db=db,
                    agency_id=msg.agency_id,
                    lead_id=msg.lead_id,
                    activity_type="email_bounced",
                    title="Email delivery failed/bounced",
                    description=msg.error_message,
                    details={"message_id": msg.id, "external_message_id": str(ext_id)},
                )
            updated += 1

    webhook_row.processed_status = "processed"
    webhook_row.processed_at = _utcnow()
    db.commit()
    return {"status": "processed", "updated": updated}
