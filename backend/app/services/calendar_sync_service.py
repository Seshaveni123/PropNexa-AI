from datetime import datetime, timedelta, timezone
import json
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.integrations.email_provider import validate_email_address
from app.integrations.google_calendar_provider import GoogleCalendarError, GoogleCalendarProvider
from app.models.entities import Appointment
from app.models.integration import ExternalCalendarEvent, IntegrationConnection
from app.models.lead import Lead
from app.models.property import Property
from app.schemas.integration import CalendarSyncStatusResponse
from app.services.crypto_service import decrypt_credentials, encrypt_credentials
from app.services.integration_service import get_connection_record
from app.services.job_service import enqueue_job
from app.services.lead_service import record_activity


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


def _timezone_offset_str(tz_name: str) -> str:
    # Default to +05:30 for Asia/Kolkata when zoneinfo or manual offset needed
    try:
        from zoneinfo import ZoneInfo

        now_local = datetime.now(ZoneInfo(tz_name))
        offset = now_local.utcoffset()
        if offset is not None:
            total_mins = int(offset.total_seconds() // 60)
            sign = "+" if total_mins >= 0 else "-"
            total_mins = abs(total_mins)
            hh, mm = divmod(total_mins, 60)
            return f"{sign}{hh:02d}:{mm:02d}"
    except Exception:
        pass
    if "kolkata" in tz_name.lower() or "calcutta" in tz_name.lower():
        return "+05:30"
    return "+00:00"


def _build_iso_start_end(
    scheduled_date: str,
    scheduled_time: str,
    end_time: Optional[str],
    tz_name: str,
) -> Dict[str, Any]:
    offset = _timezone_offset_str(tz_name)
    parts = (scheduled_time or "10:00").strip().split(":")
    hh = int(parts[0]) if len(parts) >= 1 and parts[0].isdigit() else 10
    mm = int(parts[1]) if len(parts) >= 2 and parts[1].isdigit() else 0

    start_naive = datetime.strptime(f"{scheduled_date} {hh:02d}:{mm:02d}", "%Y-%m-%d %H:%M")

    end_naive: Optional[datetime] = None
    if end_time and ":" in end_time:
        eparts = end_time.strip().split(":")
        if eparts[0].isdigit() and eparts[1].isdigit():
            try:
                end_naive = datetime.strptime(
                    f"{scheduled_date} {int(eparts[0]):02d}:{int(eparts[1]):02d}",
                    "%Y-%m-%d %H:%M",
                )
            except ValueError:
                end_naive = None
    if end_naive is None or end_naive <= start_naive:
        end_naive = start_naive + timedelta(minutes=60)

    return {
        "start": {
            "dateTime": f"{start_naive.strftime('%Y-%m-%dT%H:%M:%S')}{offset}",
            "timeZone": tz_name,
        },
        "end": {
            "dateTime": f"{end_naive.strftime('%Y-%m-%dT%H:%M:%S')}{offset}",
            "timeZone": tz_name,
        },
    }


def _ensure_valid_access_token(
    db: Session,
    conn: IntegrationConnection,
    provider_client: GoogleCalendarProvider,
) -> str:
    creds = decrypt_credentials(conn.encrypted_credentials)
    cfg = _safe_json_dict(conn.config_json)
    access_token = str(creds.get("oauth_access_token") or creds.get("access_token") or "")
    refresh_token = str(creds.get("oauth_refresh_token") or creds.get("refresh_token") or "")
    exp = _as_utc(conn.token_expires_at)

    needs_refresh = not access_token or (exp is not None and exp <= _utcnow() + timedelta(minutes=2))
    if not needs_refresh:
        return access_token

    if not refresh_token:
        if access_token:
            return access_token
        raise GoogleCalendarError("Missing Google Calendar OAuth access_token and refresh_token.")

    settings = get_settings()
    client_id = str(cfg.get("client_id") or creds.get("client_id") or settings.google_client_id or "")
    client_secret = str(creds.get("client_secret") or settings.google_client_secret or "")
    if not client_id or not client_secret:
        raise GoogleCalendarError(
            "Missing Google OAuth client credentials to refresh expired access token."
        )

    token_data = provider_client.refresh_access_token(
        refresh_token=refresh_token,
        client_id=client_id,
        client_secret=client_secret,
    )
    new_access_token = str(token_data.get("access_token") or "")
    if not new_access_token:
        raise GoogleCalendarError("Google token refresh did not return an access_token.")

    creds["oauth_access_token"] = new_access_token
    if token_data.get("refresh_token"):
        creds["oauth_refresh_token"] = token_data["refresh_token"]

    expires_in = int(token_data.get("expires_in") or 3600)
    conn.encrypted_credentials = encrypt_credentials(creds)
    conn.token_expires_at = _utcnow() + timedelta(seconds=expires_in)
    conn.last_error = None
    db.commit()
    return new_access_token


def _build_google_event_body(
    db: Session, appt: Appointment, tz_name: str
) -> Dict[str, Any]:
    lead = db.query(Lead).filter(Lead.id == appt.lead_id).first()
    prop = (
        db.query(Property).filter(Property.id == appt.property_id).first()
        if appt.property_id
        else None
    )

    lead_name = (lead.full_name or lead.name) if lead else f"Lead #{appt.lead_id}"
    prop_label = prop.property_title if prop else "Property Visit"
    summary = f"PropNexa: {appt.appointment_type.replace('_', ' ').title()} — {lead_name}"
    if prop:
        summary = f"PropNexa Site Visit: {prop_label} ({lead_name})"

    timing = _build_iso_start_end(appt.scheduled_date, appt.scheduled_time, appt.end_time, tz_name)
    desc_lines = [
        f"Buyer: {lead_name}",
        f"Type: {appt.appointment_type}",
        f"Status: {appt.status}",
    ]
    if lead and (lead.phone_number or lead.phone):
        desc_lines.append(f"Phone: {lead.phone_number or lead.phone}")
    if prop:
        desc_lines.append(f"Property: {prop.property_title} ({prop.locality}, {prop.city})")
    if appt.topic:
        desc_lines.append(f"Topic: {appt.topic}")
    if appt.notes:
        desc_lines.append(f"Notes: {appt.notes}")

    event_body: Dict[str, Any] = {
        "summary": summary,
        "location": appt.location or (f"{prop.project_name}, {prop.locality}" if prop else ""),
        "description": "\n".join(desc_lines),
        "start": timing["start"],
        "end": timing["end"],
        "extendedProperties": {
            "private": {
                "propnexa_appointment_id": str(appt.id),
                "agency_id": str(appt.agency_id),
            }
        },
    }
    if lead and lead.email and validate_email_address(lead.email):
        event_body["attendees"] = [{"email": lead.email, "displayName": lead_name}]
    return event_body


def get_calendar_status(
    db: Session,
    agency_id: int,
    user_id: Optional[int] = None,
) -> CalendarSyncStatusResponse:
    conn = get_connection_record(db, agency_id, "google_calendar", user_id=user_id)
    mappings = (
        db.query(ExternalCalendarEvent)
        .filter(ExternalCalendarEvent.agency_id == agency_id)
        .all()
    )
    synced_count = sum(1 for m in mappings if m.sync_status == "synced")
    failed_count = sum(1 for m in mappings if m.sync_status == "failed")

    if not conn or conn.status != "connected":
        return CalendarSyncStatusResponse(
            provider="google_calendar",
            connected=False,
            status=conn.status if conn else "not_connected",
            account_email=None,
            calendar_id="primary",
            synced_appointments_count=synced_count,
            failed_sync_count=failed_count,
            last_error=conn.last_error if conn else None,
            calendars=[],
        )

    cfg = _safe_json_dict(conn.config_json)
    return CalendarSyncStatusResponse(
        provider="google_calendar",
        connected=True,
        status=conn.status,
        account_email=cfg.get("account_email") or conn.display_label,
        calendar_id=str(cfg.get("calendar_id") or "primary"),
        synced_appointments_count=synced_count,
        failed_sync_count=failed_count,
        last_error=conn.last_error,
        calendars=cfg.get("calendars") or [],
    )


def sync_appointment_to_google(
    db: Session,
    agency_id: int,
    appointment_id: int,
    user_id: Optional[int] = None,
    calendar_id: Optional[str] = None,
    http_client: Optional[httpx.Client] = None,
) -> Dict[str, Any]:
    appt = (
        db.query(Appointment)
        .filter(Appointment.id == appointment_id, Appointment.agency_id == agency_id)
        .first()
    )
    if not appt:
        return {"synced": False, "skipped": True, "reason": "Appointment not found."}

    conn = get_connection_record(
        db, agency_id, "google_calendar", user_id=appt.assigned_rep_id or user_id
    )
    if not conn or conn.status != "connected":
        return {
            "synced": False,
            "skipped": True,
            "reason": "Google Calendar not connected.",
        }

    cfg = _safe_json_dict(conn.config_json)
    target_calendar_id = str(calendar_id or cfg.get("calendar_id") or "primary")
    tz_name = str(cfg.get("timezone") or get_settings().app_timezone or "Asia/Kolkata")

    mapping = (
        db.query(ExternalCalendarEvent)
        .filter(ExternalCalendarEvent.appointment_id == appt.id)
        .first()
    )
    if not mapping:
        mapping = ExternalCalendarEvent(
            agency_id=agency_id,
            user_id=appt.assigned_rep_id or user_id,
            appointment_id=appt.id,
            provider="google_calendar",
            calendar_id=target_calendar_id,
            sync_status="pending",
        )
        db.add(mapping)
        db.flush()

    provider_client = GoogleCalendarProvider(http_client=http_client)
    try:
        access_token = _ensure_valid_access_token(db, conn, provider_client)

        if (appt.status or "").lower() == "cancelled":
            if mapping.external_event_id:
                provider_client.delete_event(
                    access_token=access_token,
                    calendar_id=mapping.calendar_id or target_calendar_id,
                    external_event_id=mapping.external_event_id,
                )
            mapping.sync_status = "cancelled"
            mapping.last_synced_at = _utcnow()
            mapping.last_error = None
            db.commit()
            return {
                "synced": True,
                "status": "cancelled",
                "external_event_id": mapping.external_event_id,
            }

        event_body = _build_google_event_body(db, appt, tz_name)
        if mapping.external_event_id:
            result = provider_client.update_event(
                access_token=access_token,
                calendar_id=mapping.calendar_id or target_calendar_id,
                external_event_id=mapping.external_event_id,
                event_body=event_body,
            )
            ext_id = result.get("id") or mapping.external_event_id
        else:
            result = provider_client.create_event(
                access_token=access_token,
                calendar_id=target_calendar_id,
                event_body=event_body,
            )
            ext_id = result.get("id")
            if not ext_id:
                raise GoogleCalendarError("Google Calendar did not return an event ID.")

        mapping.calendar_id = target_calendar_id
        mapping.external_event_id = str(ext_id)
        mapping.sync_status = "synced"
        mapping.last_synced_at = _utcnow()
        mapping.last_error = None
        conn.last_error = None

        record_activity(
            db=db,
            agency_id=agency_id,
            lead_id=appt.lead_id,
            activity_type="calendar_synced",
            title="Synced appointment to Google Calendar",
            description=f"{appt.scheduled_date} {appt.scheduled_time} ({target_calendar_id})",
            user_id=user_id,
            details={"appointment_id": appt.id, "external_event_id": ext_id},
        )
        db.commit()
        return {"synced": True, "status": "synced", "external_event_id": ext_id}
    except Exception as exc:
        mapping.sync_status = "failed"
        mapping.last_error = str(exc)
        conn.last_error = str(exc)
        enqueue_job(
            db=db,
            agency_id=agency_id,
            job_type="sync_calendar_event",
            payload={"appointment_id": appt.id, "calendar_id": target_calendar_id},
            idempotency_key=f"cal_sync_appt_{appt.id}",
            commit=False,
        )
        db.commit()
        return {"synced": False, "status": "failed", "error": str(exc)}


def sync_agency_appointments(
    db: Session,
    agency_id: int,
    user_id: Optional[int] = None,
    appointment_id: Optional[int] = None,
    calendar_id: Optional[str] = None,
    http_client: Optional[httpx.Client] = None,
) -> Dict[str, Any]:
    conn = get_connection_record(db, agency_id, "google_calendar", user_id=user_id)
    if not conn or conn.status != "connected":
        return {
            "synced_count": 0,
            "failed_count": 0,
            "skipped_count": 0,
            "detail": "Google Calendar is not connected.",
        }

    if appointment_id is not None:
        res = sync_appointment_to_google(
            db=db,
            agency_id=agency_id,
            appointment_id=appointment_id,
            user_id=user_id,
            calendar_id=calendar_id,
            http_client=http_client,
        )
        return {
            "synced_count": 1 if res.get("synced") else 0,
            "failed_count": 1 if res.get("status") == "failed" else 0,
            "skipped_count": 1 if res.get("skipped") else 0,
            "detail": res.get("error") or res.get("reason") or "Sync completed.",
        }

    appts = (
        db.query(Appointment)
        .filter(Appointment.agency_id == agency_id)
        .order_by(Appointment.scheduled_date.desc(), Appointment.id.desc())
        .limit(50)
        .all()
    )
    synced = 0
    failed = 0
    skipped = 0
    for appt in appts:
        res = sync_appointment_to_google(
            db=db,
            agency_id=agency_id,
            appointment_id=appt.id,
            user_id=user_id,
            calendar_id=calendar_id,
            http_client=http_client,
        )
        if res.get("synced"):
            synced += 1
        elif res.get("skipped"):
            skipped += 1
        else:
            failed += 1

    return {
        "synced_count": synced,
        "failed_count": failed,
        "skipped_count": skipped,
        "detail": f"Synced {synced} appointments ({failed} failed, {skipped} skipped).",
    }
