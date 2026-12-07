from datetime import date, datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient

from app.models.entities import Appointment, FollowUp
from app.models.lead import Lead, LeadActivity, LeadScoreHistory
from app.models.property import Property
from app.models.user import User
from app.services import auth_service
from app.services.conversation_manager import ConversationManager
from app.tools.registry import AgentToolDispatcher


def _create_property(client: TestClient, title: str, city: str, locality: str, price: float, bhk: str = "3 BHK", is_demo: bool = False):
    resp = client.post(
        "/api/properties",
        json={
            "property_title": title,
            "project_name": f"{title} Residency",
            "developer_name": "PropNexa Developers",
            "property_type": "Apartment",
            "bhk": bhk,
            "built_up_area": 1650,
            "carpet_area": 1250,
            "price": price,
            "city": city,
            "locality": locality,
            "possession_status": "Ready to Move",
            "property_status": "Available",
            "amenities": ["Clubhouse", "Pool"],
            "featured": False,
            "is_demo": is_demo,
        },
    )
    assert resp.status_code == 201
    return resp.json()


def _create_lead(
    client: TestClient,
    name: str,
    city: str = "Bengaluru",
    locality: str = "Whitefield",
    bhk: str = "3 BHK",
    bmin: float = 14000000.0,
    bmax: float = 19000000.0,
    status: str = "new",
    temp: str = "warm",
    source: str = "website",
    deal_value: float = None,
):
    payload = {
        "full_name": name,
        "email": f"{name.lower().replace(' ', '.') }@example.com",
        "phone_number": "+91 98111 22333",
        "preferred_city": city,
        "preferred_locality": locality,
        "preferred_property_type": "Apartment",
        "preferred_bhk": bhk,
        "budget_min": bmin,
        "budget_max": bmax,
        "lead_status": status,
        "lead_temperature": temp,
        "lead_source": source,
    }
    if deal_value is not None:
        payload["deal_value"] = deal_value
    resp = client.post("/api/leads", json=payload)
    assert resp.status_code == 201
    return resp.json()


def test_lead_scoring_explanation_and_history(test_client):
    client, _app, _settings, _session_local = test_client

    # Add matching available property in Bengaluru Whitefield
    _create_property(client, "Whitefield Emerald 3BHK", "Bengaluru", "Whitefield", 16500000.0, "3 BHK", is_demo=False)

    # Create buyer lead with partial info first (missing timeline, etc.)
    lead = _create_lead(client, "Asha Menon", status="new", temp="warm")
    lead_id = lead["id"]

    # 1. Fetch intelligence -> generates initial snapshot
    intel1 = client.get(f"/api/intelligence/leads/{lead_id}")
    assert intel1.status_code == 200
    d1 = intel1.json()
    assert 0 <= d1["score"] <= 100
    assert d1["category"] in ("HOT", "WARM", "COLD")
    assert len(d1["positive_factors"]) >= 1
    assert isinstance(d1["missing_info"], list)
    assert "Target purchase timeline not captured" in d1["missing_info"]
    assert d1["conversion_prediction"]["is_estimate"] is True
    assert d1["conversion_prediction"]["method"] == "rule_based_estimate"

    # 2. Progress lead status to negotiation & complete a follow-up -> auto-recalculates score & records history
    client.patch(f"/api/leads/{lead_id}/status", json={"lead_status": "qualified", "notes": "Verified loan approval."})
    fu_resp = client.post(
        "/api/followups",
        json={
            "lead_id": lead_id,
            "title": "Confirm site visit feedback",
            "followup_type": "call",
            "scheduled_date": date.today().isoformat(),
            "scheduled_time": "11:00",
            "priority": "high",
        },
    )
    assert fu_resp.status_code == 201
    client.patch(f"/api/followups/{fu_resp.json()['id']}/complete", json={"completion_notes": "Very interested."})

    # Book a site visit
    tomorrow_str = (date.today() + timedelta(days=1)).isoformat()
    client.post(
        "/api/appointments",
        json={
            "lead_id": lead_id,
            "scheduled_date": tomorrow_str,
            "scheduled_time": "10:30",
            "appointment_type": "site_visit",
            "topic": "Whitefield Emerald Visit",
        },
    )

    # 3. Force explicit recalculation
    recalc = client.post(f"/api/intelligence/leads/{lead_id}/recalculate")
    assert recalc.status_code == 200
    d2 = recalc.json()
    assert d2["score"] > d1["score"]
    assert d2["category"] == "HOT"

    # 4. Verify score history persisted multiple entries
    hist_resp = client.get(f"/api/intelligence/leads/{lead_id}/score-history")
    assert hist_resp.status_code == 200
    history = hist_resp.json()
    assert len(history) >= 2
    assert any(h["trigger_event"] == "manual_recalculation" for h in history)
    assert any(h["trigger_event"] == "status_changed" for h in history)


def test_conversion_estimate_and_ml_evaluation(test_client):
    client, _app, _settings, session_local = test_client

    # Verify insufficient-data rule-based fallback first
    target_lead = _create_lead(client, "Rohan Verma", status="qualified", temp="hot")
    res_insufficient = client.get(f"/api/intelligence/leads/{target_lead['id']}")
    assert res_insufficient.status_code == 200
    pred1 = res_insufficient.json()["conversion_prediction"]
    assert pred1["method"] == "rule_based_estimate"
    assert pred1["is_estimate"] is True
    assert pred1["ml_evaluation"]["trained"] is False

    # Seed 36 historical labeled leads (18 converted with high engagement, 18 lost with low completeness)
    db = session_local()
    try:
        for i in range(18):
            l_conv = Lead(
                agency_id=1,
                full_name=f"Hist Converted {i}",
                email=f"conv{i}@test.com",
                phone_number="+91 90000 00001",
                preferred_city="Bengaluru",
                preferred_locality="Whitefield",
                preferred_property_type="Apartment",
                preferred_bhk="3 BHK",
                preferred_area_min=1500.0,
                budget_min=15000000.0,
                budget_max=19000000.0,
                lead_source="referral",
                lead_status="converted",
                lead_temperature="hot",
                deal_value=17000000.0,
            )
            l_lost = Lead(
                agency_id=1,
                full_name=f"Hist Lost {i}",
                preferred_city="Bengaluru",
                lead_source="advertisement",
                lead_status="lost",
                lead_temperature="cold",
            )
            db.add(l_conv)
            db.add(l_lost)
        db.commit()
    finally:
        db.close()

    # Now ML evaluation should train stratified model with held-out evaluation metrics
    res_ml = client.get(f"/api/intelligence/leads/{target_lead['id']}")
    assert res_ml.status_code == 200
    pred2 = res_ml.json()["conversion_prediction"]
    assert pred2["method"] == "ml_logistic_regression"
    assert pred2["ml_evaluation"]["trained"] is True
    assert pred2["ml_evaluation"]["sample_count"] == 36
    assert pred2["ml_evaluation"]["train_size"] == 27
    assert pred2["ml_evaluation"]["test_size"] == 9
    assert pred2["ml_evaluation"]["roc_auc"] is not None
    assert pred2["ml_evaluation"]["pr_auc"] is not None


def test_sales_funnel_conversions_and_sources(test_client):
    client, _app, _settings, _session_local = test_client

    l1 = _create_lead(client, "Funnel Lead 1", source="referral", status="new")
    l2 = _create_lead(client, "Funnel Lead 2", source="website", status="new")
    l3 = _create_lead(client, "Funnel Lead 3", source="referral", status="lost")

    # Progress l1 cleanly through status transitions
    client.patch(f"/api/leads/{l1['id']}/status", json={"lead_status": "contacted"})
    client.patch(f"/api/leads/{l1['id']}/status", json={"lead_status": "qualified"})
    client.patch(f"/api/leads/{l1['id']}/status", json={"lead_status": "converted"})

    funnel_resp = client.get("/api/analytics/sales-funnel")
    assert funnel_resp.status_code == 200
    funnel = funnel_resp.json()
    assert funnel["total_leads"] == 3
    assert funnel["overall_conversion_rate"] == 33.3
    stages = {s["stage"]: s for s in funnel["stages"]}
    assert stages["new"]["count"] == 3
    assert stages["converted"]["count"] == 1
    assert stages["lost"]["count"] == 1
    # Verify actual stage duration was computed on observed transitions
    assert stages["contacted"]["duration_sample_count"] >= 1

    conv_resp = client.get("/api/analytics/conversions")
    assert conv_resp.status_code == 200
    assert conv_resp.json()["converted_leads"] == 1
    assert conv_resp.json()["lost_leads"] == 1

    src_resp = client.get("/api/analytics/lead-sources")
    assert src_resp.status_code == 200
    assert src_resp.json()["best_performing_source"] == "referral"


def test_representative_performance_rbac_and_agency_isolation(test_client):
    client, app, _settings, session_local = test_client

    # Create a sales_rep user in Agency 1 and another lead in Agency 999
    db = session_local()
    try:
        rep_user = User(
            agency_id=1,
            email="rep1@propnexa.ai",
            password_hash=auth_service.hash_password("RepPass123!"),
            name="Rep One",
            company="Test Agency",
            role="sales_rep",
        )
        other_rep = User(
            agency_id=1,
            email="rep2@propnexa.ai",
            password_hash=auth_service.hash_password("RepPass123!"),
            name="Rep Two",
            company="Test Agency",
            role="sales_rep",
        )
        db.add(rep_user)
        db.add(other_rep)
        db.flush()

        # Lead in Agency 999 (must NEVER be exposed)
        secret_lead = Lead(
            agency_id=999,
            full_name="Secret Agency 999 Buyer",
            preferred_city="Mumbai",
            lead_status="converted",
            deal_value=99000000.0,
        )
        db.add(secret_lead)
        db.commit()
        rep1_id = rep_user.id
        rep2_id = other_rep.id
        secret_id = secret_lead.id
    finally:
        db.close()

    # Assign leads to Rep 1 and Rep 2 as Admin
    l1 = _create_lead(client, "Buyer For Rep 1", status="converted")
    l2 = _create_lead(client, "Buyer For Rep 2", status="qualified")
    client.post(f"/api/leads/{l1['id']}/assign", json={"assigned_rep_id": rep1_id})
    client.post(f"/api/leads/{l2['id']}/assign", json={"assigned_rep_id": rep2_id})

    # Admin sees agency-wide reps
    admin_rep_resp = client.get("/api/analytics/representatives")
    assert admin_rep_resp.status_code == 200
    admin_data = admin_rep_resp.json()
    assert admin_data["rbac_scope"] == "agency_wide"
    assert len(admin_data["representatives"]) >= 2

    # Agency isolation checks against Agency 999 lead
    assert client.get(f"/api/intelligence/leads/{secret_id}").status_code == 404
    assert client.get(f"/api/intelligence/leads/{secret_id}/score-history").status_code == 404
    assert client.post(f"/api/intelligence/leads/{secret_id}/recalculate").status_code == 404

    # Log in as Rep One -> RBAC restricts /analytics/representatives to self_only
    login_resp = client.post("/api/auth/login", json={"email": "rep1@propnexa.ai", "password": "RepPass123!"})
    assert login_resp.status_code == 200
    rep_token = login_resp.json()["access_token"]
    rep_resp = client.get(
        "/api/analytics/representatives",
        headers={"Authorization": f"Bearer {rep_token}"},
    )
    assert rep_resp.status_code == 200
    rep_data = rep_resp.json()
    assert rep_data["rbac_scope"] == "self_only"
    assert len(rep_data["representatives"]) == 1
    assert rep_data["representatives"][0]["rep_id"] == rep1_id


def test_property_demand_and_revenue_forecast(test_client):
    client, _app, _settings, _session_local = test_client

    _create_property(client, "Verified Luxury Apt", "Bengaluru", "Whitefield", 18000000.0, "3 BHK", is_demo=False)
    _create_property(client, "Demo Showcase Villa", "Mumbai", "Powai", 35000000.0, "4 BHK", is_demo=True)

    _create_lead(client, "Converted Buyer", city="Bengaluru", status="converted", deal_value=17500000.0)
    _create_lead(client, "Active Buyer 1", city="Bengaluru", bmin=15000000.0, bmax=20000000.0, status="negotiation", temp="hot")
    _create_lead(client, "Lost Buyer", city="Mumbai", bmin=30000000.0, bmax=40000000.0, status="lost", temp="cold")

    # 1. Property demand distinguishes verified vs demo
    dem_resp = client.get("/api/analytics/property-demand")
    assert dem_resp.status_code == 200
    dem = dem_resp.json()
    assert dem["inventory_breakdown"]["verified_listings"] == 1
    assert dem["inventory_breakdown"]["demo_listings"] == 1
    assert dem["top_cities"][0]["name"] == "Bengaluru"

    # 2. Revenue forecast separates confirmed converted value vs weighted active pipeline
    rev_resp = client.get("/api/analytics/revenue-forecast")
    assert rev_resp.status_code == 200
    rev = rev_resp.json()
    assert rev["is_estimate"] is True
    assert rev["converted_deal_value"] == 17500000.0
    assert rev["converted_deals_with_recorded_value"] == 1
    assert rev["eligible_active_leads"] == 1
    assert rev["potential_pipeline_value"] == 17500000.0
    assert 0 < rev["weighted_pipeline_value"] < rev["potential_pipeline_value"]


def test_date_filtering_validation_and_empty_datasets(test_client):
    client, _app, _settings, _session_local = test_client

    # 1. Empty agency dataset handles safely without 500s
    assert client.get("/api/intelligence/leads").status_code == 200
    assert client.get("/api/analytics/overview").json()["total_leads"] == 0
    assert client.get("/api/analytics/sales-funnel").json()["total_leads"] == 0
    assert client.get("/api/analytics/property-demand").json()["top_cities"] == []
    assert client.get("/api/analytics/revenue-forecast").json()["weighted_pipeline_value"] == 0.0

    # 2. Invalid date range returns 400
    bad_date = client.get("/api/analytics/overview?start_date=2026-12-10&end_date=2026-12-01")
    assert bad_date.status_code == 400


def test_ai_insights_and_bi_agent_tools(test_client):
    client, _app, _settings, session_local = test_client

    _create_property(client, "Indiranagar Heights", "Bengaluru", "Indiranagar", 21000000.0, "3 BHK", is_demo=False)
    _create_lead(client, "Vikram Khanna", city="Bengaluru", locality="Indiranagar", status="qualified", temp="hot")

    # 1. AI Business Intelligence Insight Endpoint
    bi_resp = client.post(
        "/api/analytics/ai-insights",
        json={"question": "Which leads should my team prioritize today and which localities have demand?"},
    )
    assert bi_resp.status_code == 200
    bi = bi_resp.json()
    assert "Vikram Khanna" in bi["answer"] or "Indiranagar" in bi["answer"]
    assert bi["metrics_used"]["overview"]["total_leads"] == 1
    assert "measured" in bi["data_vs_estimates_note"].lower()

    # 2. BI Tools in AgentToolDispatcher
    db = session_local()
    try:
        cm = ConversationManager()
        dispatcher = AgentToolDispatcher(
            conversation_manager=cm,
            timezone_name="Asia/Kolkata",
            agency_id=1,
            user_role="admin",
            user_id=1,
        )
        sid = "bi_tool_session"
        cm.get_or_create_session(db, session_id=sid, channel="text")

        ov_res = dispatcher.execute(db, sid, "get_sales_overview_analytics", {})
        assert ov_res["status"] == "ok"
        assert ov_res["total_leads"] == 1

        pri_res = dispatcher.execute(db, sid, "get_priority_leads_intelligence", {"segment": "all"})
        assert pri_res["status"] == "ok"
        assert len(pri_res["leads"]) == 1

        dem_res = dispatcher.execute(db, sid, "get_property_demand_analytics", {})
        assert dem_res["status"] == "ok"
        assert dem_res["top_localities"][0]["name"] == "Indiranagar"

        fun_res = dispatcher.execute(db, sid, "get_sales_funnel_and_forecast", {})
        assert fun_res["status"] == "ok"
        assert fun_res["funnel_total_leads"] == 1
    finally:
        db.close()
