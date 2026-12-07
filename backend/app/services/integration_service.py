from datetime import datetime, timedelta, timezone
import json
from typing import Any, Dict, List, Optional

from fastapi import HTTPException, status
import httpx
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.integrations.email_provider import (
    EmailProviderError,
    send_email_via_provider,
    test_email_connection,
    validate_email_address,
)
from app.integrations.google_calendar_provider import GoogleCalendarError, GoogleCalendarProvider
from app.integrations.whatsapp_provider import WhatsAppCloudProvider, WhatsAppProviderError
from app.models.integration import IntegrationConnection
from app.schemas.integration import (
    EmailConfigureRequest,
    GoogleCalendarConnectConfigRequest,
    IntegrationConnectionResponse,
    IntegrationTestResponse,
    WhatsAppConnectRequest,
)
from app.services.crypto_service import decrypt_credentials, encrypt_credentials, mask_secret


def _safe_json_dict(raw: Optional[str]) -> Dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


def _to_connection_response(
    conn: Optional[IntegrationConnection],
    agency_id: int,
    provider: str,
) -> IntegrationConnectionResponse:
    if conn is None:
        return IntegrationConnectionResponse(
            id=None,
            agency_id=agency_id,
            provider=provider,  # type: ignore[arg-type]
            status="not_connected",
            config={},
            has_credentials=False,
        )

    creds = decrypt_credentials(conn.encrypted_credentials)
    secret_sample = (
        creds.get("access_token")
        or creds.get("smtp_password")
        or creds.get("api_key")
        or creds.get("oauth_access_token")
    )
    config = _safe_json_dict(conn.config_json)
    # Defense-in-depth: strip any accidentally placed sensitive keys from config output
    for k in ("access_token", "app_secret", "smtp_password", "api_key", "client_secret", "refresh_token"):
        config.pop(k, None)

    return IntegrationConnectionResponse(
        id=conn.id,
        agency_id=conn.agency_id,
        user_id=conn.user_id,
        provider=conn.provider,  # type: ignore[arg-type]
        status=conn.status,
        display_label=conn.display_label,
        config=config,
        has_credentials=bool(creds),
        masked_credential_preview=mask_secret(secret_sample),
        token_expires_at=conn.token_expires_at,
        last_tested_at=conn.last_tested_at,
        last_error=conn.last_error,
        updated_at=conn.updated_at,
    )


def get_connection_record(
    db: Session,
    agency_id: int,
    provider: str,
    user_id: Optional[int] = None,
) -> Optional[IntegrationConnection]:
    q = db.query(IntegrationConnection).filter(
        IntegrationConnection.agency_id == agency_id,
        IntegrationConnection.provider == provider,
    )
    if user_id is not None and provider == "google_calendar":
        # Prefer rep-level connection if found, otherwise agency fallback
        rep_conn = q.filter(IntegrationConnection.user_id == user_id).first()
        if rep_conn:
            return rep_conn
    return q.first()


def list_integrations(
    db: Session, agency_id: int, user_id: Optional[int] = None
) -> List[IntegrationConnectionResponse]:
    results: List[IntegrationConnectionResponse] = []
    for prov in ("whatsapp", "email", "google_calendar"):
        conn = get_connection_record(db, agency_id=agency_id, provider=prov, user_id=user_id)
        results.append(_to_connection_response(conn, agency_id=agency_id, provider=prov))
    return results


def connect_whatsapp(
    db: Session,
    agency_id: int,
    payload: WhatsAppConnectRequest,
    user_id: Optional[int] = None,
    http_client: Optional[httpx.Client] = None,
    verify_live: bool = False,
) -> IntegrationConnectionResponse:
    conn = get_connection_record(db, agency_id=agency_id, provider="whatsapp")
    existing_creds = decrypt_credentials(conn.encrypted_credentials) if conn else {}

    access_token = payload.access_token or existing_creds.get("access_token")
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="WhatsApp Cloud API access_token is required.",
        )

    creds = {
        "access_token": access_token.strip(),
        "app_secret": (payload.app_secret or existing_creds.get("app_secret") or "").strip(),
    }
    config = {
        "phone_number_id": payload.phone_number_id.strip(),
        "waba_id": (payload.waba_id or "").strip(),
        "business_phone": payload.business_phone.strip(),
        "verify_token": (payload.verify_token or get_settings().whatsapp_verify_token).strip(),
        "webhook_verified": bool(_safe_json_dict(conn.config_json).get("webhook_verified", False)) if conn else False,
    }

    conn_status = "connected"
    last_err = None
    tested_at = None
    if verify_live or http_client is not None:
        wa = WhatsAppCloudProvider(http_client=http_client)
        try:
            wa.test_connection(config["phone_number_id"], creds["access_token"])
            tested_at = datetime.now(timezone.utc)
        except WhatsAppProviderError as exc:
            conn_status = "error"
            last_err = str(exc)

    if conn is None:
        conn = IntegrationConnection(
            agency_id=agency_id,
            user_id=user_id,
            provider="whatsapp",
        )
        db.add(conn)

    conn.status = conn_status
    conn.display_label = payload.business_phone.strip()
    conn.config_json = json.dumps(config)
    conn.encrypted_credentials = encrypt_credentials(creds)
    conn.last_tested_at = tested_at
    conn.last_error = last_err
    conn.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(conn)
    return _to_connection_response(conn, agency_id=agency_id, provider="whatsapp")


def configure_email(
    db: Session,
    agency_id: int,
    payload: EmailConfigureRequest,
    user_id: Optional[int] = None,
    http_client: Optional[httpx.Client] = None,
    verify_live: bool = False,
) -> IntegrationConnectionResponse:
    if not validate_email_address(payload.sender_email):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid sender email address format.",
        )

    conn = get_connection_record(db, agency_id=agency_id, provider="email")
    existing_creds = decrypt_credentials(conn.encrypted_credentials) if conn else {}

    if payload.provider_type == "smtp":
        pwd = (payload.smtp_password or existing_creds.get("smtp_password") or "").strip()
        host = (payload.smtp_host or "").strip()
        if not host or not pwd:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="SMTP host and password are required.",
            )
        creds = {"smtp_password": pwd}
    else:
        api_key = (payload.api_key or existing_creds.get("api_key") or "").strip()
        if not api_key:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"API key is required for {payload.provider_type}.",
            )
        creds = {"api_key": api_key}

    config = {
        "provider_type": payload.provider_type,
        "sender_email": payload.sender_email.strip(),
        "sender_name": payload.sender_name.strip(),
        "smtp_host": (payload.smtp_host or "").strip(),
        "smtp_port": payload.smtp_port,
        "smtp_username": (payload.smtp_username or payload.sender_email).strip(),
        "use_tls": payload.use_tls,
    }

    conn_status = "connected"
    last_err = None
    tested_at = None
    if verify_live or http_client is not None:
        try:
            test_email_connection(payload.provider_type, config, creds, http_client=http_client)
            tested_at = datetime.now(timezone.utc)
        except EmailProviderError as exc:
            conn_status = "error"
            last_err = str(exc)

    if conn is None:
        conn = IntegrationConnection(
            agency_id=agency_id,
            user_id=user_id,
            provider="email",
        )
        db.add(conn)

    conn.status = conn_status
    conn.display_label = payload.sender_email.strip()
    conn.config_json = json.dumps(config)
    conn.encrypted_credentials = encrypt_credentials(creds)
    conn.last_tested_at = tested_at
    conn.last_error = last_err
    conn.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(conn)
    return _to_connection_response(conn, agency_id=agency_id, provider="email")


def build_google_oauth_url(
    db: Session,
    agency_id: int,
    user_id: int,
    config_override: Optional[GoogleCalendarConnectConfigRequest] = None,
    settings: Optional[Settings] = None,
) -> Dict[str, Any]:
    cfg = settings or get_settings()
    conn = get_connection_record(db, agency_id=agency_id, provider="google_calendar", user_id=user_id)
    existing_creds = decrypt_credentials(conn.encrypted_credentials) if conn else {}
    existing_cfg = _safe_json_dict(conn.config_json) if conn else {}

    client_id = (
        (config_override.client_id if config_override else None)
        or existing_cfg.get("client_id")
        or cfg.google_client_id
    )
    client_secret = (
        (config_override.client_secret if config_override else None)
        or existing_creds.get("client_secret")
        or cfg.google_client_secret
    )
    redirect_uri = (
        (config_override.redirect_uri if config_override else None)
        or existing_cfg.get("redirect_uri")
        or cfg.google_redirect_uri
    )
    calendar_id = (
        (config_override.calendar_id if config_override else None)
        or existing_cfg.get("calendar_id")
        or "primary"
    )

    if not client_id or not client_secret:
        return {
            "configured": False,
            "authorization_url": None,
            "detail": (
                "Google OAuth Client ID & Client Secret are not configured. "
                "Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in backend .env or provide them in Integrations settings."
            ),
        }

    # Save non-secret OAuth client_id & encrypted client_secret on pending connection so callback can complete exchange
    if conn is None:
        conn = IntegrationConnection(
            agency_id=agency_id,
            user_id=user_id,
            provider="google_calendar",
            status="not_connected",
        )
        db.add(conn)

    existing_cfg.update({"client_id": client_id, "redirect_uri": redirect_uri, "calendar_id": calendar_id})
    existing_creds["client_secret"] = client_secret
    conn.config_json = json.dumps(existing_cfg)
    conn.encrypted_credentials = encrypt_credentials(existing_creds, cfg)
    db.commit()

    gcal = GoogleCalendarProvider()
    state_token = gcal.sign_oauth_state(agency_id=agency_id, user_id=user_id, secret_key=cfg.jwt_secret_key)
    auth_url = gcal.build_authorization_url(client_id=client_id, redirect_uri=redirect_uri, state=state_token)

    return {
        "configured": True,
        "authorization_url": auth_url,
        "state": state_token,
        "redirect_uri": redirect_uri,
    }


def handle_google_oauth_callback(
    db: Session,
    code: str,
    state: str,
    http_client: Optional[httpx.Client] = None,
    settings: Optional[Settings] = None,
) -> IntegrationConnectionResponse:
    cfg = settings or get_settings()
    gcal = GoogleCalendarProvider(http_client=http_client)
    try:
        state_data = gcal.verify_oauth_state(state, cfg.jwt_secret_key)
    except GoogleCalendarError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    agency_id = int(state_data["agency_id"])
    user_id = int(state_data["user_id"])

    conn = get_connection_record(db, agency_id=agency_id, provider="google_calendar", user_id=user_id)
    existing_creds = decrypt_credentials(conn.encrypted_credentials, cfg) if conn else {}
    existing_cfg = _safe_json_dict(conn.config_json) if conn else {}

    client_id = existing_cfg.get("client_id") or cfg.google_client_id
    client_secret = existing_creds.get("client_secret") or cfg.google_client_secret
    redirect_uri = existing_cfg.get("redirect_uri") or cfg.google_redirect_uri

    if not client_id or not client_secret:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google OAuth client credentials are not configured.",
        )

    try:
        tokens = gcal.exchange_code_for_tokens(
            code=code, client_id=client_id, client_secret=client_secret, redirect_uri=redirect_uri
        )
    except GoogleCalendarError as exc:
        if conn:
            conn.status = "error"
            conn.last_error = str(exc)
            db.commit()
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    access_token = tokens.get("access_token")
    if not access_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Google OAuth response did not return an access_token.",
        )

    refresh_token = tokens.get("refresh_token") or existing_creds.get("oauth_refresh_token")
    expires_in = int(tokens.get("expires_in") or 3600)
    expires_at = datetime.now(timezone.utc) + timedelta(seconds=expires_in)

    account_email = gcal.get_user_email(access_token) or existing_cfg.get("account_email") or "Google Calendar Connected"
    try:
        calendars = gcal.list_calendars(access_token)
    except Exception:
        calendars = []

    existing_cfg.update(
        {
            "account_email": account_email,
            "calendar_id": existing_cfg.get("calendar_id") or "primary",
            "calendars": calendars,
        }
    )
    existing_creds.update(
        {
            "client_secret": client_secret,
            "oauth_access_token": access_token,
            "oauth_refresh_token": refresh_token,
        }
    )

    if conn is None:
        conn = IntegrationConnection(
            agency_id=agency_id,
            user_id=user_id,
            provider="google_calendar",
        )
        db.add(conn)

    conn.status = "connected"
    conn.display_label = account_email
    conn.config_json = json.dumps(existing_cfg)
    conn.encrypted_credentials = encrypt_credentials(existing_creds, cfg)
    conn.token_expires_at = expires_at
    conn.last_tested_at = datetime.now(timezone.utc)
    conn.last_error = None
    conn.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(conn)
    return _to_connection_response(conn, agency_id=agency_id, provider="google_calendar")


def test_integration(
    db: Session,
    agency_id: int,
    provider: str,
    user_id: Optional[int] = None,
    test_recipient: Optional[str] = None,
    http_client: Optional[httpx.Client] = None,
) -> IntegrationTestResponse:
    now = datetime.now(timezone.utc)
    conn = get_connection_record(db, agency_id=agency_id, provider=provider, user_id=user_id)
    creds = decrypt_credentials(conn.encrypted_credentials) if conn else {}
    if not conn or conn.status in ("disconnected", "not_connected") or not creds:
        return IntegrationTestResponse(
            provider=provider,
            success=False,
            status="not_connected",
            detail=f"{provider.replace('_', ' ').title()} integration is not connected. Save credentials first.",
            tested_at=now,
        )

    config = _safe_json_dict(conn.config_json)

    try:
        if provider == "whatsapp":
            wa = WhatsAppCloudProvider(http_client=http_client)
            res = wa.test_connection(config.get("phone_number_id", ""), creds.get("access_token", ""))
            detail = f"Verified WhatsApp phone: {res.get('display_phone_number') or config.get('business_phone')}"
        elif provider == "email":
            res = test_email_connection(
                config.get("provider_type", "smtp"), config, creds, http_client=http_client
            )
            detail = res.get("detail", "Email provider verified.")
            if test_recipient:
                clean_recipient = test_recipient.strip()
                if not validate_email_address(clean_recipient):
                    raise EmailProviderError(f"Invalid test recipient email address: '{clean_recipient}'")
                send_email_via_provider(
                    provider_type=config.get("provider_type", "smtp"),
                    config=config,
                    credentials=creds,
                    to_email=clean_recipient,
                    subject="PropNexa Email Integration Test",
                    body="This verification email confirms your PropNexa email provider configuration is working.",
                    http_client=http_client,
                )
                detail = f"{detail} Test email sent to {clean_recipient}."
        elif provider == "google_calendar":
            gcal = GoogleCalendarProvider(http_client=http_client)
            cals = gcal.list_calendars(creds.get("oauth_access_token", ""))
            config["calendars"] = cals
            conn.config_json = json.dumps(config)
            detail = f"Connected to Google Calendar ({len(cals)} calendar(s) accessible)."
        else:
            raise ValueError(f"Unsupported provider: {provider}")

        conn.status = "connected"
        conn.last_tested_at = now
        conn.last_error = None
        db.commit()
        return IntegrationTestResponse(
            provider=provider, success=True, status="connected", detail=detail, tested_at=now
        )
    except (WhatsAppProviderError, EmailProviderError, GoogleCalendarError, ValueError) as exc:
        conn.status = "error"
        conn.last_tested_at = now
        conn.last_error = str(exc)
        db.commit()
        return IntegrationTestResponse(
            provider=provider, success=False, status="error", detail=str(exc), tested_at=now
        )


def disconnect_integration(
    db: Session,
    agency_id: int,
    provider: str,
    user_id: Optional[int] = None,
) -> IntegrationConnectionResponse:
    conn = get_connection_record(db, agency_id=agency_id, provider=provider, user_id=user_id)
    if conn is None:
        return _to_connection_response(None, agency_id=agency_id, provider=provider)

    conn.status = "disconnected"
    conn.encrypted_credentials = None
    conn.token_expires_at = None
    conn.last_error = None
    conn.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(conn)
    return _to_connection_response(conn, agency_id=agency_id, provider=provider)
