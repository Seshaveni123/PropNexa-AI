from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.integrations.email_provider import EmailProviderError
from app.models.entities import Appointment
from app.models.integration import (
    AutomationExecutionLog,
    AutomationRule,
    BackgroundJob,
    CommunicationMessage,
    ExternalCalendarEvent,
    IntegrationConnection,
    WebhookEvent,
)
from app.models.lead import Lead, LeadActivity
from app.services import job_service


def _create_lead(client: TestClient, name: str, email: str, phone: str, opted_out: bool = False):
    resp = client.post(
        "/api/leads",
        json={
            "full_name": name,
            "email": email,
            "phone_number": phone,
            "whatsapp_number": phone,
            "preferred_city": "Bengaluru",
            "preferred_locality": "Whitefield",
            "preferred_property_type": "Apartment",
            "preferred_bhk": "3 BHK",
            "budget_min": 12000000.0,
            "budget_max": 18000000.0,
            "whatsapp_opt_in": not opted_out,
            "email_opt_in": not opted_out,
            "opted_out": opted_out,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _sign_whatsapp_payload(raw_bytes: bytes, app_secret: str) -> str:
    mac = hmac.new(app_secret.encode("utf-8"), raw_bytes, hashlib.sha256).hexdigest()
    return f"sha256={mac}"


def test_whatsapp_connect_secret_masking_and_webhook_security(test_client):
    client, _app, _settings, TestingSessionLocal = test_client

    # 1. Connect WhatsApp Business Cloud API
    conn_resp = client.post(
        "/api/integrations/whatsapp/connect",
        json={
            "phone_number_id": "109876543210",
            "waba_id": "waba_999",
            "business_phone": "+919800011223",
            "access_token": "EAAG_SUPER_SECRET_META_TOKEN_12345",
            "app_secret": "meta_hmac_secret_abc",
            "verify_token": "propnexa_verify_123",
        },
    )
    assert conn_resp.status_code == 200, conn_resp.text
    conn_data = conn_resp.json()
    assert conn_data["status"] == "connected"
    assert conn_data["has_credentials"] is True
    assert "EAAG_SUPER_SECRET_META_TOKEN_12345" not in json.dumps(conn_data)
    assert "meta_hmac_secret_abc" not in json.dumps(conn_data)

    # List integrations also masks secrets
    list_resp = client.get("/api/integrations")
    assert list_resp.status_code == 200
    assert "EAAG_SUPER_SECRET_META_TOKEN_12345" not in list_resp.text

    # 2. Webhook Challenge Verification
    ok_challenge = client.get(
        "/api/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "propnexa_verify_123",
            "hub.challenge": "987654",
        },
    )
    assert ok_challenge.status_code == 200
    assert ok_challenge.text == "987654"

    bad_challenge = client.get(
        "/api/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "wrong_token",
            "hub.challenge": "987654",
        },
    )
    assert bad_challenge.status_code == 403

    # 3. Create buyer lead & test 24h window restriction before inbound message
    lead = _create_lead(client, "Ananya Iyer", "ananya@example.com", "+919845099887")
    blocked_win = client.post(
        "/api/communications/whatsapp/send",
        json={
            "lead_id": lead["id"],
            "message_type": "text",
            "body": "Hello outside 24h window",
        },
    )
    assert blocked_win.status_code == 400
    assert "24-hour" in blocked_win.json()["detail"]

    # 4. Send template message (mocked Meta Graph API -> accepted_by_provider, never delivered!)
    with patch(
        "app.integrations.whatsapp_provider.WhatsAppCloudProvider.send_template_message",
        return_value={"accepted": True, "external_message_id": "wamid.out.1", "status": "accepted_by_provider"},
    ):
        tpl_send = client.post(
            "/api/communications/whatsapp/send",
            json={
                "lead_id": lead["id"],
                "message_type": "template",
                "template_name": "propnexa_welcome",
                "body": "Welcome Ananya!",
                "idempotency_key": "wa_welcome_ananya_1",
            },
        )
        assert tpl_send.status_code == 200, tpl_send.text
        msg_obj = tpl_send.json()
        assert msg_obj["status"] == "accepted_by_provider"
        assert msg_obj["external_message_id"] == "wamid.out.1"

        # Replay same idempotency_key returns existing without creating second record
        dup_send = client.post(
            "/api/communications/whatsapp/send",
            json={
                "lead_id": lead["id"],
                "message_type": "template",
                "template_name": "propnexa_welcome",
                "body": "Welcome Ananya!",
                "idempotency_key": "wa_welcome_ananya_1",
            },
        )
        assert dup_send.status_code == 200
        assert dup_send.json()["id"] == msg_obj["id"]

    # 5. Webhook invalid signature must be rejected 403
    inbound_payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "metadata": {"phone_number_id": "109876543210"},
                            "messages": [
                                {
                                    "id": "wamid.in.1",
                                    "from": "919845099887",
                                    "type": "text",
                                    "text": {"body": "Hi, please share floor plans for Whitefield."},
                                }
                            ],
                            "statuses": [
                                {"id": "wamid.out.1", "status": "delivered"},
                                {"id": "wamid.out.1", "status": "read"},
                            ],
                        }
                    }
                ]
            }
        ]
    }
    raw_in = json.dumps(inbound_payload).encode("utf-8")
    bad_sig_resp = client.post(
        "/api/webhooks/whatsapp",
        content=raw_in,
        headers={"X-Hub-Signature-256": "sha256=deadbeef", "Content-Type": "application/json"},
    )
    assert bad_sig_resp.status_code == 403

    # 6. Valid signature processes inbound, opens 24h window, updates delivery/read statuses
    good_sig = _sign_whatsapp_payload(raw_in, "meta_hmac_secret_abc")
    good_resp = client.post(
        "/api/webhooks/whatsapp",
        content=raw_in,
        headers={"X-Hub-Signature-256": good_sig, "Content-Type": "application/json"},
    )
    assert good_resp.status_code == 200, good_resp.text
    assert good_resp.json()["inbound_processed"] == 1
    assert good_resp.json()["statuses_updated"] == 2

    # Replay same webhook payload is safely deduplicated
    replay_resp = client.post(
        "/api/webhooks/whatsapp",
        content=raw_in,
        headers={"X-Hub-Signature-256": good_sig, "Content-Type": "application/json"},
    )
    assert replay_resp.status_code == 200
    assert replay_resp.json()["status"] == "duplicate_ignored"

    # Outbound message is now 'read' strictly from webhook
    updated_msg = client.get(f"/api/communications/{msg_obj['id']}").json()
    assert updated_msg["status"] == "read"
    assert updated_msg["delivered_at"] is not None
    assert updated_msg["read_at"] is not None

    # Free-form text message is now allowed inside 24h window!
    with patch(
        "app.integrations.whatsapp_provider.WhatsAppCloudProvider.send_text_message",
        return_value={"accepted": True, "external_message_id": "wamid.out.2", "status": "accepted_by_provider"},
    ):
        text_send = client.post(
            "/api/communications/whatsapp/send",
            json={
                "lead_id": lead["id"],
                "message_type": "text",
                "body": "Sending the 3 BHK brochure right now.",
            },
        )
        assert text_send.status_code == 200
        assert text_send.json()["status"] == "accepted_by_provider"

    # 7. Inbound STOP keyword triggers automatic opt-out and blocks future sends
    stop_payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "metadata": {"phone_number_id": "109876543210"},
                            "messages": [
                                {
                                    "id": "wamid.in.stop",
                                    "from": "919845099887",
                                    "type": "text",
                                    "text": {"body": "STOP"},
                                }
                            ],
                        }
                    }
                ]
            }
        ]
    }
    raw_stop = json.dumps(stop_payload).encode("utf-8")
    stop_resp = client.post(
        "/api/webhooks/whatsapp",
        content=raw_stop,
        headers={
            "X-Hub-Signature-256": _sign_whatsapp_payload(raw_stop, "meta_hmac_secret_abc"),
            "Content-Type": "application/json",
        },
    )
    assert stop_resp.status_code == 200

    blocked_optout = client.post(
        "/api/communications/whatsapp/send",
        json={
            "lead_id": lead["id"],
            "message_type": "template",
            "template_name": "propnexa_welcome",
        },
    )
    assert blocked_optout.status_code == 403


def test_email_configure_send_failure_retry_and_webhook(test_client):
    client, _app, _settings, TestingSessionLocal = test_client

    # Unconfigured email test returns not_connected
    unconf_test = client.post("/api/integrations/email/test", json={})
    assert unconf_test.status_code == 200
    assert unconf_test.json()["success"] is False
    assert unconf_test.json()["status"] == "not_connected"

    # verify_live=true with failing provider verification sets status='error' (never 'connected')
    with patch(
        "app.services.integration_service.test_email_connection",
        side_effect=EmailProviderError("SendGrid validation failed (HTTP 401)"),
    ):
        bad_cfg = client.post(
            "/api/integrations/email/configure?verify_live=true",
            json={
                "provider_type": "sendgrid",
                "sender_email": "advisory@propnexa.ai",
                "api_key": "SG.bad_key",
            },
        )
        assert bad_cfg.status_code == 200
        assert bad_cfg.json()["status"] == "error"
        assert "HTTP 401" in bad_cfg.json()["last_error"]

    # test_integration with test_recipient validates connection and dispatches verification email
    with patch(
        "app.services.integration_service.test_email_connection",
        return_value={"status": "ok", "provider": "sendgrid", "detail": "SendGrid API key verified."},
    ), patch(
        "app.services.integration_service.send_email_via_provider",
        return_value={"accepted": True, "status": "accepted_by_provider", "external_message_id": "sg_test_1"},
    ) as mock_test_send:
        ok_test = client.post(
            "/api/integrations/email/test",
            json={"test_recipient": "verify@example.com"},
        )
        assert ok_test.status_code == 200
        assert ok_test.json()["success"] is True
        assert ok_test.json()["status"] == "connected"
        assert "verify@example.com" in ok_test.json()["detail"]
        assert mock_test_send.call_count == 1

    cfg_resp = client.post(
        "/api/integrations/email/configure",
        json={
            "provider_type": "sendgrid",
            "sender_email": "advisory@propnexa.ai",
            "sender_name": "PropNexa Advisory",
            "api_key": "SG.secret_test_key_999",
        },
    )
    assert cfg_resp.status_code == 200
    assert cfg_resp.json()["status"] == "connected"
    assert "SG.secret_test_key_999" not in cfg_resp.text

    lead = _create_lead(client, "Vikram Nair", "vikram.nair@example.com", "+919811199000")

    # Failure does NOT fake delivery; sets status=failed and queues BackgroundJob
    with patch(
        "app.services.communication_service.send_email_via_provider",
        side_effect=RuntimeError("SendGrid temporary 503 outage"),
    ):
        fail_resp = client.post(
            "/api/communications/email/send",
            json={
                "lead_id": lead["id"],
                "subject": "Whitefield Luxury Options",
                "body": "Hello Vikram, attached are 3 matching listings.",
            },
        )
        assert fail_resp.status_code == 200
        failed_msg = fail_resp.json()
        assert failed_msg["status"] == "failed"
        assert "503" in failed_msg["error_message"]

    with TestingSessionLocal() as db:
        jobs = db.query(BackgroundJob).filter(BackgroundJob.job_type == "retry_communication").all()
        assert len(jobs) == 1

    # Manual retry succeeds and updates status to accepted_by_provider
    with patch(
        "app.services.communication_service.send_email_via_provider",
        return_value={"accepted": True, "external_message_id": "sg_msg_001", "status": "accepted_by_provider"},
    ):
        retry_resp = client.post(f"/api/communications/{failed_msg['id']}/retry")
        assert retry_resp.status_code == 200
        retried = retry_resp.json()
        assert retried["status"] == "accepted_by_provider"
        assert retried["retry_count"] == 1
        assert retried["external_message_id"] == "sg_msg_001"

    # SendGrid webhook transitions status to delivered
    wh_resp = client.post(
        "/api/webhooks/email/sendgrid",
        json=[{"event": "delivered", "sg_message_id": "sg_msg_001"}],
    )
    assert wh_resp.status_code == 200
    assert wh_resp.json()["updated"] == 1

    final_msg = client.get(f"/api/communications/{failed_msg['id']}").json()
    assert final_msg["status"] == "delivered"


def test_google_calendar_oauth_refresh_and_appointment_sync_lifecycle(test_client):
    client, _app, _settings, TestingSessionLocal = test_client

    # 1. Start OAuth flow
    oauth_init = client.post(
        "/api/integrations/google-calendar/connect",
        json={
            "client_id": "google-client-123",
            "client_secret": "google-secret-xyz",
            "calendar_id": "primary",
        },
    )
    assert oauth_init.status_code == 200, oauth_init.text
    oauth_data = oauth_init.json()
    assert oauth_data["configured"] is True
    assert "accounts.google.com" in oauth_data["authorization_url"]
    state_token = oauth_data["state"]

    # Invalid tampered state must fail
    bad_cb = client.get(
        "/api/integrations/google-calendar/callback",
        params={"code": "auth_code_1", "state": "tampered.state", "format": "json"},
    )
    assert bad_cb.status_code == 400

    # Valid OAuth callback with mocked Google token + userinfo endpoints
    with patch(
        "app.integrations.google_calendar_provider.GoogleCalendarProvider.exchange_code_for_tokens",
        return_value={
            "access_token": "ya29.initial_token",
            "refresh_token": "1//refresh_token_abc",
            "expires_in": 3600,
        },
    ), patch(
        "app.integrations.google_calendar_provider.GoogleCalendarProvider.get_user_email",
        return_value="rep.calendar@propnexa.ai",
    ), patch(
        "app.integrations.google_calendar_provider.GoogleCalendarProvider.list_calendars",
        return_value=[{"id": "primary", "summary": "PropNexa Primary"}],
    ):
        cb_resp = client.get(
            "/api/integrations/google-calendar/callback",
            params={"code": "auth_code_1", "state": state_token, "format": "json"},
        )
        assert cb_resp.status_code == 200, cb_resp.text
        assert cb_resp.json()["status"] == "connected"
        assert cb_resp.json()["display_label"] == "rep.calendar@propnexa.ai"

    # Force token expiration in DB to verify automatic refresh_access_token path!
    with TestingSessionLocal() as db:
        conn = (
            db.query(IntegrationConnection)
            .filter(IntegrationConnection.provider == "google_calendar")
            .first()
        )
        assert conn is not None
        conn.token_expires_at = datetime.now(timezone.utc) - timedelta(minutes=10)
        db.commit()

    lead = _create_lead(client, "Rohan Kulkarni", "rohan@example.com", "+919820199111")

    with patch(
        "app.integrations.google_calendar_provider.GoogleCalendarProvider.refresh_access_token",
        return_value={"access_token": "ya29.refreshed_token", "expires_in": 3600},
    ) as mock_refresh, patch(
        "app.integrations.google_calendar_provider.GoogleCalendarProvider.create_event",
        return_value={"id": "gcal_evt_101"},
    ) as mock_create, patch(
        "app.integrations.google_calendar_provider.GoogleCalendarProvider.update_event",
        return_value={"id": "gcal_evt_101"},
    ) as mock_update, patch(
        "app.integrations.google_calendar_provider.GoogleCalendarProvider.delete_event",
        return_value=True,
    ) as mock_delete:
        # Create appointment -> auto-refreshes token & creates Google event
        appt_resp = client.post(
            "/api/appointments",
            json={
                "lead_id": lead["id"],
                "appointment_type": "site_visit",
                "scheduled_date": "2026-12-20",
                "scheduled_time": "10:30",
                "topic": "Skyline 3BHK Walkthrough",
            },
        )
        assert appt_resp.status_code == 201, appt_resp.text
        appt = appt_resp.json()
        assert appt["external_sync_status"] == "synced"
        assert appt["external_event_id"] == "gcal_evt_101"
        assert mock_refresh.call_count == 1
        assert mock_create.call_count == 1

        # Reschedule appointment -> calls update_event (no duplicate event created!)
        upd_resp = client.put(
            f"/api/appointments/{appt['id']}",
            json={"scheduled_time": "14:30", "status": "rescheduled"},
        )
        assert upd_resp.status_code == 200
        assert mock_create.call_count == 1
        assert mock_update.call_count == 1

        # Cancel appointment -> deletes external event & sets sync status cancelled
        cancel_resp = client.post(
            f"/api/appointments/{appt['id']}/cancel",
            json={"reason": "Buyer postponed"},
        )
        assert cancel_resp.status_code == 200
        assert cancel_resp.json()["external_sync_status"] == "cancelled"
        assert mock_delete.call_count == 1

    # Disconnect Google Calendar -> internal scheduling still works cleanly!
    disc_resp = client.post("/api/calendar/disconnect")
    assert disc_resp.status_code == 200
    assert disc_resp.json()["status"] == "disconnected"

    local_appt = client.post(
        "/api/appointments",
        json={
            "lead_id": lead["id"],
            "appointment_type": "site_visit",
            "scheduled_date": "2026-12-22",
            "scheduled_time": "10:30",
            "topic": "Internal-only Visit",
        },
    )
    assert local_appt.status_code == 201
    assert local_appt.json()["external_sync_status"] is None


def test_automation_rep_review_opt_out_rbac_and_agency_isolation(test_client):
    client, _app, _settings, TestingSessionLocal = test_client

    # Configure email integration
    client.post(
        "/api/integrations/email/configure",
        json={
            "provider_type": "sendgrid",
            "sender_email": "hello@propnexa.ai",
            "api_key": "SG.automation_test_key",
        },
    )

    # Enable "New Lead Welcome Dossier (Email)" rule with rep_review=True
    rules = client.get("/api/automation/rules").json()
    welcome_email_rule = next(
        r for r in rules if r["trigger_event"] == "lead_created" and r["channel"] == "email"
    )
    upd = client.put(
        f"/api/automation/rules/{welcome_email_rule['id']}",
        json={"is_enabled": True, "require_rep_review": True},
    )
    assert upd.status_code == 200
    assert upd.json()["is_enabled"] is True

    # 1. Create opted-in lead -> generates pending_review draft & audit log without sending externally
    lead = _create_lead(client, "Sneha Reddy", "sneha@example.com", "+919845011122", opted_out=False)
    comms = client.get("/api/communications", params={"lead_id": lead["id"]}).json()["items"]
    assert len(comms) == 1
    assert comms[0]["status"] == "pending_review"

    history = client.get("/api/automation/history").json()
    assert any(h["lead_id"] == lead["id"] and h["status"] == "queued_review" for h in history)

    # Rep approves draft -> dispatches email cleanly
    with patch(
        "app.services.communication_service.send_email_via_provider",
        return_value={"accepted": True, "external_message_id": "sg_auto_1", "status": "accepted_by_provider"},
    ):
        approve_resp = client.post(f"/api/communications/{comms[0]['id']}/retry")
        assert approve_resp.status_code == 200
        assert approve_resp.json()["status"] == "accepted_by_provider"

    # 2. Opted-out lead -> automation logs skipped_opt_out and does NOT queue any message
    opted_out_lead = _create_lead(
        client, "Opted Out Buyer", "noemail@example.com", "+919845022233", opted_out=True
    )
    oo_comms = client.get("/api/communications", params={"lead_id": opted_out_lead["id"]}).json()["items"]
    assert len(oo_comms) == 0
    history2 = client.get("/api/automation/history").json()
    assert any(
        h["lead_id"] == opted_out_lead["id"] and h["status"] == "skipped_opt_out" for h in history2
    )

    # 3. RBAC check: create sales_rep user and verify they get 403 on admin config routes
    rep_create = client.post(
        "/api/auth/users",
        json={
            "name": "Field Rep",
            "email": "rep9@propnexa.ai",
            "password": "RepPassword123",
            "role": "sales_rep",
        },
    )
    assert rep_create.status_code in (200, 201)
    rep_login = client.post(
        "/api/auth/login",
        json={"email": "rep9@propnexa.ai", "password": "RepPassword123"},
    ).json()["access_token"]

    admin_headers = dict(client.headers)
    client.headers["Authorization"] = f"Bearer {rep_login}"
    assert client.post(
        "/api/integrations/whatsapp/connect",
        json={"phone_number_id": "123", "business_phone": "+919999999999", "access_token": "secret12345678"},
    ).status_code == 403
    assert client.patch(
        f"/api/automation/rules/{welcome_email_rule['id']}/toggle",
        json={"is_enabled": False},
    ).status_code == 403
    assert client.get("/api/integrations").status_code == 200

    # 4. Multi-Agency Isolation: register Agency B and ensure Agency A data is isolated
    client.headers.pop("Authorization", None)
    reg_b = client.post(
        "/api/auth/register",
        json={
            "name": "Agency B Admin",
            "email": "adminb9@otheragency.ai",
            "company": "Other Realty",
            "password": "OtherPassword123",
        },
    )
    assert reg_b.status_code == 201
    token_b = client.post(
        "/api/auth/login",
        json={"email": "adminb9@otheragency.ai", "password": "OtherPassword123"},
    ).json()["access_token"]
    client.headers["Authorization"] = f"Bearer {token_b}"

    b_comms = client.get("/api/communications").json()
    assert b_comms["total"] == 0
    b_get_a = client.get(f"/api/communications/{comms[0]['id']}")
    assert b_get_a.status_code == 404

    client.headers.update(admin_headers)


def test_background_job_backoff_and_dead_letter():
    # Direct unit test of job retry backoff & dead-letter transition
    from app.database.session import Base
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine)
    with SessionLocal() as db:
        from app.models.agency import Agency

        agency = Agency(agency_name="Retry Test Agency")
        db.add(agency)
        db.commit()
        db.refresh(agency)

        job = job_service.enqueue_job(
            db=db,
            agency_id=agency.id,
            job_type="test_retry",
            payload={"x": 1},
            idempotency_key="job_retry_unique_1",
            max_attempts=2,
        )
        # Duplicate enqueue with same idempotency_key returns existing job
        dup = job_service.enqueue_job(
            db=db,
            agency_id=agency.id,
            job_type="test_retry",
            payload={"x": 1},
            idempotency_key="job_retry_unique_1",
            max_attempts=2,
        )
        assert dup.id == job.id

        # First failure -> status stays failed with future next_run_at
        job_service.mark_job_failed(db, job, "Transient failure 1")
        db.refresh(job)
        assert job.attempts == 1
        assert job.status == "failed"

        # Second failure reaches max_attempts=2 -> transitions to dead_letter
        job_service.mark_job_failed(db, job, "Permanent failure 2")
        db.refresh(job)
        assert job.attempts == 2
        assert job.status == "dead_letter"
