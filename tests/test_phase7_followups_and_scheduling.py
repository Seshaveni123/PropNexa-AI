from datetime import date, datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient

from app.models.entities import Appointment, FollowUp, Notification
from app.models.lead import Lead, LeadActivity
from app.services.conversation_manager import ConversationManager
from app.tools.registry import AgentToolDispatcher


def _create_sample_lead(client: TestClient, name="Ananya Rao", temp="hot", status="new"):
    resp = client.post(
        "/api/leads",
        json={
            "full_name": name,
            "email": f"{name.lower().replace(' ', '')}@example.com",
            "phone_number": "+91 98888 77777",
            "preferred_city": "Bengaluru",
            "preferred_locality": "Whitefield",
            "preferred_property_type": "Apartment",
            "preferred_bhk": "3 BHK",
            "budget_min": 15000000.0,
            "budget_max": 20000000.0,
            "lead_temperature": temp,
            "lead_status": status,
        },
    )
    assert resp.status_code == 201
    return resp.json()


def test_followup_crud_and_activity_logging(test_client):
    client, _app, _settings, _session_local = test_client
    lead = _create_sample_lead(client, name="Karthik Iyer", temp="hot")
    lead_id = lead["id"]

    today_str = date.today().isoformat()

    # 1. Create Follow-up
    create_payload = {
        "lead_id": lead_id,
        "title": "Call Karthik regarding Prestige 3 BHK floor plans",
        "description": "Discuss premium clubhouse amenities and payment schedule.",
        "followup_type": "call",
        "scheduled_date": today_str,
        "scheduled_time": "11:00",
        "priority": "high",
        "reminder_minutes_before": 30,
    }
    create_resp = client.post("/api/followups", json=create_payload)
    assert create_resp.status_code == 201
    fu = create_resp.json()
    assert fu["id"] > 0
    assert fu["lead_id"] == lead_id
    assert fu["lead_name"] == "Karthik Iyer"
    assert fu["title"] == create_payload["title"]
    assert fu["priority"] == "high"
    assert fu["status"] == "pending"
    fu_id = fu["id"]

    # 2. Check Lead Activity Timeline contains follow-up event
    details_resp = client.get(f"/api/leads/{lead_id}/details")
    assert details_resp.status_code == 200
    activities = details_resp.json()["activities"]
    act_types = [a["activity_type"] for a in activities]
    assert "followup_created" in act_types

    # 3. List follow-ups with counts
    list_resp = client.get("/api/followups?date_filter=today")
    assert list_resp.status_code == 200
    list_data = list_resp.json()
    assert list_data["total"] >= 1
    assert list_data["today_count"] >= 1
    assert any(item["id"] == fu_id for item in list_data["items"])

    # 4. Reschedule Follow-up
    tomorrow_str = (date.today() + timedelta(days=1)).isoformat()
    reschedule_resp = client.patch(
        f"/api/followups/{fu_id}/reschedule",
        json={
            "scheduled_date": tomorrow_str,
            "scheduled_time": "15:30",
            "reason": "Buyer in afternoon client presentation",
        },
    )
    assert reschedule_resp.status_code == 200
    rescheduled = reschedule_resp.json()
    assert rescheduled["scheduled_date"] == tomorrow_str
    assert rescheduled["scheduled_time"] == "15:30"
    assert rescheduled["status"] == "pending"

    # 5. Complete Follow-up with notes
    complete_resp = client.patch(
        f"/api/followups/{fu_id}/complete",
        json={"completion_notes": "Client requested site visit this weekend for tower B."},
    )
    assert complete_resp.status_code == 200
    completed = complete_resp.json()
    assert completed["status"] == "completed"
    assert "tower B" in completed["completion_notes"]

    # 6. Verify activity timeline recorded completed status
    details_after = client.get(f"/api/leads/{lead_id}/details").json()
    act_after = [a["activity_type"] for a in details_after["activities"]]
    assert "followup_completed" in act_after

    # 7. Delete Follow-up
    del_resp = client.delete(f"/api/followups/{fu_id}")
    assert del_resp.status_code == 204


def test_smart_followup_suggestions(test_client):
    client, _app, _settings, _session_local = test_client
    hot_lead = _create_sample_lead(client, name="Sunita Rao", temp="hot", status="qualified")

    # Fetch suggestions
    sug_resp = client.get("/api/followups/suggestions")
    assert sug_resp.status_code == 200
    suggestions = sug_resp.json()
    assert isinstance(suggestions, list)
    assert len(suggestions) > 0

    # Ensure Sunita is suggested as high priority outreach
    sunita_sug = next((s for s in suggestions if s["lead_id"] == hot_lead["id"]), None)
    assert sunita_sug is not None
    assert sunita_sug["lead_temperature"] == "hot"
    assert sunita_sug["suggested_priority"] in ("high", "urgent")
    assert "Hot Buyer" in sunita_sug["suggested_title"]

    # Create follow-up accepting suggestion
    accept_resp = client.post(
        "/api/followups",
        json={
            "lead_id": sunita_sug["lead_id"],
            "title": sunita_sug["suggested_title"],
            "followup_type": sunita_sug["suggested_type"],
            "scheduled_date": sunita_sug["suggested_date"],
            "scheduled_time": sunita_sug["suggested_time"],
            "priority": sunita_sug["suggested_priority"],
            "description": sunita_sug["reason"],
        },
    )
    assert accept_resp.status_code == 201

    # Verify suggestion is now omitted since active pending follow-up exists
    sug_resp2 = client.get("/api/followups/suggestions")
    sugs2 = sug_resp2.json()
    assert not any(s["lead_id"] == hot_lead["id"] for s in sugs2)


def test_appointment_scheduling_and_conflict_prevention(test_client):
    client, _app, _settings, _session_local = test_client
    lead = _create_sample_lead(client, name="Deepak Sen", temp="warm")
    lead_id = lead["id"]

    target_date = (date.today() + timedelta(days=2)).isoformat()
    slot_time = "10:30"

    # 1. Check available slots
    slot_resp = client.get(f"/api/appointments/slots?date={target_date}")
    assert slot_resp.status_code == 200
    assert slot_time in slot_resp.json()["available_slots"]

    # 2. Book site visit
    book_payload = {
        "lead_id": lead_id,
        "scheduled_date": target_date,
        "scheduled_time": slot_time,
        "topic": "Prestige Finsbury Park Site Visit",
        "appointment_type": "site_visit",
        "location": "Bagalur Main Road, KIADB Aerospace Park",
        "notes": "Buyer requires inspection of east-facing 3 BHK corner units.",
        "reminder_minutes_before": 60,
    }
    book_resp = client.post("/api/appointments", json=book_payload)
    assert book_resp.status_code == 201
    appt = book_resp.json()
    assert appt["id"] > 0
    assert appt["lead_id"] == lead_id
    assert appt["appointment_type"] == "site_visit"
    assert appt["scheduled_date"] == target_date
    assert appt["scheduled_time"] == slot_time
    assert appt["status"] in ("Confirmed", "scheduled")
    appt_id = appt["id"]

    # 3. Test double-booking conflict prevention
    dup_resp = client.post("/api/appointments", json=book_payload)
    assert dup_resp.status_code == 409
    assert "already booked" in dup_resp.json()["detail"].lower()

    # 4. Verify slot is now removed from available slots
    slot_resp2 = client.get(f"/api/appointments/slots?date={target_date}")
    assert slot_resp2.status_code == 200
    assert slot_time not in slot_resp2.json()["available_slots"]

    # 5. List appointments with filter
    list_resp = client.get(f"/api/appointments?date_filter={target_date}")
    assert list_resp.status_code == 200
    appts = list_resp.json()
    assert any(a["id"] == appt_id for a in appts)

    # 6. Update appointment notes
    update_resp = client.put(
        f"/api/appointments/{appt_id}",
        json={"notes": "Updated: Client will arrive with architect."},
    )
    assert update_resp.status_code == 200
    assert "architect" in update_resp.json()["notes"]

    # 7. Cancel appointment
    cancel_resp = client.post(
        f"/api/appointments/{appt_id}/cancel",
        json={"reason": "Customer postponed due to travel"},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["status"] == "cancelled"

    # Slot should now be available again
    slot_resp3 = client.get(f"/api/appointments/slots?date={target_date}")
    assert slot_time in slot_resp3.json()["available_slots"]


def test_in_app_notifications_and_reminders(test_client):
    client, _app, _settings, _session_local = test_client
    lead = _create_sample_lead(client, name="Meera Patel", temp="hot")
    today_str = date.today().isoformat()

    # 1. Create a follow-up for today
    client.post(
        "/api/followups",
        json={
            "lead_id": lead["id"],
            "title": "Discuss booking token amount for Meera",
            "followup_type": "call",
            "scheduled_date": today_str,
            "scheduled_time": "14:30",
            "priority": "urgent",
        },
    )

    # 2. Trigger automated reminder generation
    rem_resp = client.post("/api/notifications/reminders/generate")
    assert rem_resp.status_code == 200
    assert rem_resp.json()["reminders_generated"] >= 1

    # 3. List notifications
    notif_resp = client.get("/api/notifications")
    assert notif_resp.status_code == 200
    data = notif_resp.json()
    assert data["total"] >= 1
    assert data["unread_count"] >= 1
    notif_item = data["items"][0]
    notif_id = notif_item["id"]

    # 4. Mark specific notification as read
    read_resp = client.patch(f"/api/notifications/{notif_id}/read")
    assert read_resp.status_code == 200
    assert read_resp.json()["is_read"] is True

    # 5. Mark all as read
    all_read_resp = client.post("/api/notifications/read-all")
    assert all_read_resp.status_code == 200

    notif_resp2 = client.get("/api/notifications?unread_only=true")
    assert notif_resp2.status_code == 200
    assert notif_resp2.json()["unread_count"] == 0


def test_ai_followup_and_scheduling_tools(test_client):
    _client, _app, _settings, session_local = test_client
    db = session_local()
    try:
        cm = ConversationManager()
        dispatcher = AgentToolDispatcher(
            conversation_manager=cm,
            timezone_name="Asia/Kolkata",
            agency_id=1,
        )

        session_id = "test_phase7_session_001"
        cm.get_or_create_session(db, session_id=session_id, channel="text")
        cm.update_session_memory(
            db,
            session_id,
            {
                "name": "Naveen Chawla",
                "phone": "+91 97777 66666",
                "email": "naveen.c@example.com",
                "city": "Bengaluru",
            },
        )

        # 1. Tool: create_followup
        fu_res = dispatcher.execute(
            db,
            session_id=session_id,
            tool_name="create_followup",
            arguments={
                "title": "Send cost sheet to Naveen",
                "date": "tomorrow",
                "time": "11:00",
                "followup_type": "whatsapp",
                "priority": "high",
            },
        )
        assert fu_res["status"] == "ok"
        assert fu_res["followup_id"] > 0
        assert "tomorrow" not in fu_res["scheduled_date"]  # resolved to YYYY-MM-DD

        # 2. Tool: list_pending_followups
        list_res = dispatcher.execute(
            db,
            session_id=session_id,
            tool_name="list_pending_followups",
            arguments={},
        )
        assert list_res["status"] == "ok"
        assert list_res["total"] >= 1
        assert any(f["title"] == "Send cost sheet to Naveen" for f in list_res["followups"])

        # 3. Tool: schedule_site_visit
        visit_res = dispatcher.execute(
            db,
            session_id=session_id,
            tool_name="schedule_site_visit",
            arguments={
                "date": "tomorrow",
                "time": "14:30",
                "location": "Godrej Splendour Project Site, Whitefield",
                "notes": "Customer interested in 3 BHK high-floor units.",
            },
        )
        assert visit_res["status"] == "confirmed"
        assert visit_res["appointment_id"] > 0
        appt_id = visit_res["appointment_id"]

        # 4. Tool: get_upcoming_appointments
        up_res = dispatcher.execute(
            db,
            session_id=session_id,
            tool_name="get_upcoming_appointments",
            arguments={"date": "upcoming"},
        )
        assert up_res["status"] == "ok"
        assert up_res["total"] >= 1

        # 5. Tool: reschedule_appointment
        resched_res = dispatcher.execute(
            db,
            session_id=session_id,
            tool_name="reschedule_appointment",
            arguments={
                "appointment_id": appt_id,
                "new_date": "tomorrow",
                "new_time": "16:00",
                "reason": "Traffic delay",
            },
        )
        assert resched_res["status"] == "rescheduled"
        assert resched_res["scheduled_time"] == "16:00"

    finally:
        db.close()


def test_agency_tenant_isolation_phase7(test_client):
    client, _app, _settings, session_local = test_client
    db = session_local()
    try:
        # Create a lead and follow-up in Agency 999 directly in DB
        lead_agency2 = Lead(
            agency_id=999,
            full_name="Other Agency Buyer",
            email="other@agency2.com",
            phone_number="+91 91111 22222",
            lead_status="new",
            lead_temperature="cold",
        )
        db.add(lead_agency2)
        db.flush()

        fu_agency2 = FollowUp(
            agency_id=999,
            lead_id=lead_agency2.id,
            title="Secret Agency 2 Task",
            scheduled_date="2026-12-15",
            scheduled_time="10:00",
            priority="low",
            status="pending",
        )
        appt_agency2 = Appointment(
            agency_id=999,
            lead_id=lead_agency2.id,
            scheduled_date="2026-12-15",
            scheduled_time="11:00",
            topic="Secret Agency 2 Site Visit",
            status="confirmed",
        )
        db.add(fu_agency2)
        db.add(appt_agency2)
        db.commit()

        fu_id = fu_agency2.id
        appt_id = appt_agency2.id

        # Authenticated user is from Agency 1
        # 1. Attempt to get Agency 999 follow-up -> 404
        get_fu = client.get(f"/api/followups/{fu_id}")
        assert get_fu.status_code == 404

        # 2. Attempt to complete Agency 999 follow-up -> 404
        comp_fu = client.patch(f"/api/followups/{fu_id}/complete")
        assert comp_fu.status_code == 404

        # 3. Attempt to get Agency 999 appointment -> 404
        get_appt = client.get(f"/api/appointments/{appt_id}")
        assert get_appt.status_code == 404

        # 4. Attempt to cancel Agency 999 appointment -> 404
        cancel_appt = client.post(f"/api/appointments/{appt_id}/cancel")
        assert cancel_appt.status_code == 404

    finally:
        db.close()
