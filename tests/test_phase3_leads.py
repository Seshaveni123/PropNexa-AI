from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient


def test_lead_crud_and_real_estate_attributes(test_client):
    client, _app, _settings, _session_local = test_client

    # 1. Create a real estate buyer lead
    create_payload = {
        "full_name": "Rohan & Priya Varma",
        "email": "rohan.varma@fintech.io",
        "phone_number": "+91 98450 99887",
        "whatsapp_number": "+91 98450 99887",
        "budget_min": 18000000.0,
        "budget_max": 22000000.0,
        "preferred_city": "Bengaluru",
        "preferred_locality": "Sarjapur Road",
        "preferred_property_type": "Apartment",
        "preferred_bhk": "3 BHK",
        "preferred_area_min": 1600.0,
        "preferred_area_max": 1950.0,
        "purpose": "buy",
        "lead_source": "website",
        "lead_status": "new",
        "lead_temperature": "hot",
        "notes": "Looking for possession within 3 months.",
    }
    create_resp = client.post("/api/leads", json=create_payload)
    assert create_resp.status_code == 201
    lead = create_resp.json()
    assert lead["id"] > 0
    assert lead["full_name"] == "Rohan & Priya Varma"
    assert lead["preferred_city"] == "Bengaluru"
    assert lead["preferred_bhk"] == "3 BHK"
    assert lead["lead_status"] == "new"
    assert lead["lead_temperature"] == "hot"
    assert lead["is_demo"] is False

    lead_id = lead["id"]

    # 2. Get lead details with initial activity
    details_resp = client.get(f"/api/leads/{lead_id}/details")
    assert details_resp.status_code == 200
    details = details_resp.json()
    assert details["lead"]["id"] == lead_id
    assert len(details["activities"]) >= 1
    assert details["activities"][0]["activity_type"] == "lead_created"

    # 3. Update lead status
    status_resp = client.patch(
        f"/api/leads/{lead_id}/status",
        json={"lead_status": "site_visit", "notes": "Scheduled site visit for Sunday."},
    )
    assert status_resp.status_code == 200
    assert status_resp.json()["lead_status"] == "site_visit"

    # 4. Add manual note / activity
    note_resp = client.post(
        f"/api/leads/{lead_id}/activities",
        json={
            "activity_type": "note_added",
            "title": "Buyer Feedback",
            "description": "Customer liked the 14th floor layout and Italian marble finish.",
        },
    )
    assert note_resp.status_code == 201
    assert note_resp.json()["activity_type"] == "note_added"

    # 5. Check updated details activity timeline
    details_resp_2 = client.get(f"/api/leads/{lead_id}/details")
    activities = details_resp_2.json()["activities"]
    assert len(activities) >= 3
    act_types = [a["activity_type"] for a in activities]
    assert "status_changed" in act_types
    assert "note_added" in act_types

    # 6. Delete lead (admin has permission)
    del_resp = client.delete(f"/api/leads/{lead_id}")
    assert del_resp.status_code == 200
    assert client.get(f"/api/leads/{lead_id}").status_code == 404


def test_multi_agency_lead_isolation(test_client):
    client, _app, _settings, _session_local = test_client

    # Agency A (conftest default user, agency_id = 1)
    lead_a_resp = client.post(
        "/api/leads",
        json={
            "full_name": "Agency A Exclusive Client",
            "email": "client.a@agencyone.com",
            "phone_number": "+91 99999 11111",
            "preferred_city": "Mumbai",
            "budget_min": 30000000.0,
            "budget_max": 45000000.0,
            "lead_status": "new",
        },
    )
    assert lead_a_resp.status_code == 201
    lead_a = lead_a_resp.json()

    # Register User B in Agency B
    reg_b = client.post(
        "/api/auth/register",
        json={
            "name": "Agency B Admin",
            "email": "admin@agencytwo.com",
            "password": "Password123!",
            "company": "Agency Two Realty",
        },
    )
    assert reg_b.status_code == 201

    login_b = client.post(
        "/api/auth/login",
        json={"email": "admin@agencytwo.com", "password": "Password123!"},
    )
    token_b = login_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # User B lists leads -> Must NOT see Agency A's lead
    list_b = client.get("/api/leads", headers=headers_b)
    assert list_b.status_code == 200
    b_lead_ids = [l["id"] for l in list_b.json()]
    assert lead_a["id"] not in b_lead_ids

    # User B attempts to access Agency A's lead directly -> 404 Not Found
    get_b = client.get(f"/api/leads/{lead_a['id']}", headers=headers_b)
    assert get_b.status_code == 404

    # User B attempts to update Agency A's lead -> 404 Not Found
    patch_b = client.patch(
        f"/api/leads/{lead_a['id']}",
        json={"notes": "Hacked"},
        headers=headers_b,
    )
    assert patch_b.status_code == 404

    # User B attempts to delete Agency A's lead -> 404 Not Found
    del_b = client.delete(f"/api/leads/{lead_a['id']}", headers=headers_b)
    assert del_b.status_code == 404


def test_lead_rep_assignment_validation(test_client):
    client, _app, _settings, _session_local = test_client

    # Create lead in Agency A
    lead_resp = client.post(
        "/api/leads",
        json={"full_name": "Test Assignee", "phone_number": "+91 98765 00000"},
    )
    lead_id = lead_resp.json()["id"]

    # Register user in Agency B
    client.post(
        "/api/auth/register",
        json={
            "name": "Outside Rep",
            "email": "outside.rep@otheragency.com",
            "password": "Password123!",
            "company": "Other Agency",
        },
    )
    # Get Outside Rep user ID by logging in and checking /me
    login_out = client.post(
        "/api/auth/login",
        json={"email": "outside.rep@otheragency.com", "password": "Password123!"},
    )
    out_headers = {"Authorization": f"Bearer {login_out.json()['access_token']}"}
    me_resp = client.get("/api/auth/me", headers=out_headers)
    outside_user_id = me_resp.json()["id"]

    # Agency A admin attempts to assign lead to Outside Rep from Agency B -> 400 Bad Request
    assign_resp = client.patch(
        f"/api/leads/{lead_id}/assign",
        json={"assigned_rep_id": outside_user_id, "notes": "Cross-agency assign attempt"},
    )
    assert assign_resp.status_code == 400
    assert "does not belong to your agency" in assign_resp.json()["detail"]


def test_lead_filters_sorting_and_demo_seed(test_client):
    client, _app, _settings, _session_local = test_client

    # Seed demo leads
    seed_resp = client.post("/api/leads/demo/seed")
    assert seed_resp.status_code == 201
    demos = seed_resp.json()
    assert len(demos) == 6
    assert all(d["is_demo"] is True for d in demos)

    # Filter by city = 'Bengaluru'
    blr_resp = client.get("/api/leads?city=Bengaluru")
    assert blr_resp.status_code == 200
    assert len(blr_resp.json()) >= 1
    assert any(l["preferred_city"] == "Bengaluru" for l in blr_resp.json())

    # Filter by temperature = 'hot'
    hot_resp = client.get("/api/leads?temperature=hot")
    assert hot_resp.status_code == 200
    assert all(l["lead_temperature"] == "hot" for l in hot_resp.json())

    # Pagination test
    page_resp = client.get("/api/leads?page=1&page_size=2")
    assert page_resp.status_code == 200
    page_data = page_resp.json()
    assert "items" in page_data
    assert len(page_data["items"]) == 2
    assert page_data["total"] >= 6
    assert page_data["page"] == 1

    # Lead summary metrics
    summary_resp = client.get("/api/leads/summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert summary["total_leads"] >= 6
    assert summary["demo_leads"] >= 6
    assert summary["hot_leads"] >= 1
