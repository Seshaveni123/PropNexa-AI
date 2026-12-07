import pytest
from fastapi.testclient import TestClient


def test_buyer_property_matching_algorithm_and_scoring(test_client):
    client, _app, _settings, _session_local = test_client

    # Seed demo properties for agency
    prop_seed = client.post("/api/properties/demo/seed")
    assert prop_seed.status_code == 201

    # 1. Create a buyer lead tailored for the Bengaluru property:
    # Target: 3 BHK Sky Residence at Prestige Lakeside (₹1.85 Cr, Bengaluru, Whitefield, 1850 sq.ft, Apartment)
    lead_resp = client.post(
        "/api/leads",
        json={
            "full_name": "Ramesh Gupta",
            "email": "ramesh.gupta@corp.in",
            "phone_number": "+91 98450 11223",
            "budget_min": 17000000.0,
            "budget_max": 20000000.0,
            "preferred_city": "Bengaluru",
            "preferred_locality": "Whitefield",
            "preferred_property_type": "Apartment",
            "preferred_bhk": "3 BHK",
            "preferred_area_min": 1700.0,
            "preferred_area_max": 2000.0,
            "purpose": "buy",
        },
    )
    assert lead_resp.status_code == 201
    lead_id = lead_resp.json()["id"]

    # Fetch property matches
    matches_resp = client.get(f"/api/leads/{lead_id}/property-matches")
    assert matches_resp.status_code == 200
    data = matches_resp.json()
    assert data["lead_id"] == lead_id
    assert len(data["matches"]) > 0

    top_match = data["matches"][0]
    assert top_match["property"]["city"] == "Bengaluru"
    assert top_match["property"]["bhk"] == "3 BHK"
    assert top_match["match_score"] >= 85
    assert top_match["compatibility_tier"] == "Exceptional Match"
    assert top_match["budget_score"] == 30
    assert top_match["location_score"] == 25
    assert top_match["property_type_score"] == 15
    assert top_match["bhk_score"] == 15
    assert len(top_match["matching_criteria"]) >= 4
    assert "automated algorithmic affinity estimate" in top_match["disclaimer"]


def test_unavailable_properties_are_never_recommended(test_client):
    client, _app, _settings, _session_local = test_client

    # Create an available property
    avail_resp = client.post(
        "/api/properties",
        json={
            "property_title": "Available Test Villa",
            "project_name": "Green Meadows",
            "property_type": "Villa",
            "bhk": "4 BHK",
            "price": 35000000.0,
            "city": "Bengaluru",
            "locality": "Hebbal",
            "property_status": "Available",
            "possession_status": "Ready to Move",
        },
    )
    assert avail_resp.status_code == 201
    avail_id = avail_resp.json()["id"]

    # Create a sold property with identical preferences
    sold_resp = client.post(
        "/api/properties",
        json={
            "property_title": "Sold Out Test Villa",
            "project_name": "Green Meadows",
            "property_type": "Villa",
            "bhk": "4 BHK",
            "price": 35000000.0,
            "city": "Bengaluru",
            "locality": "Hebbal",
            "property_status": "Sold",
            "possession_status": "Ready to Move",
        },
    )
    assert sold_resp.status_code == 201
    sold_id = sold_resp.json()["id"]

    # Create buyer lead matching these villas
    lead_resp = client.post(
        "/api/leads",
        json={
            "full_name": "Villa Buyer",
            "preferred_city": "Bengaluru",
            "preferred_property_type": "Villa",
            "preferred_bhk": "4 BHK",
            "budget_max": 40000000.0,
        },
    )
    lead_id = lead_resp.json()["id"]

    # Check property matches
    matches_resp = client.get(f"/api/leads/{lead_id}/property-matches")
    assert matches_resp.status_code == 200
    matched_ids = [m["property"]["id"] for m in matches_resp.json()["matches"]]

    # Available property MUST be matched
    assert avail_id in matched_ids
    # Sold property MUST NEVER be recommended
    assert sold_id not in matched_ids


def test_agency_isolation_in_property_matching(test_client):
    client, _app, _settings, _session_local = test_client

    # Agency A creates lead
    lead_a = client.post(
        "/api/leads",
        json={"full_name": "Agency A Prospect", "preferred_city": "Mumbai"},
    ).json()

    # Register and sign in Agency B
    client.post(
        "/api/auth/register",
        json={
            "name": "B Admin",
            "email": "b.admin@agencyb.com",
            "password": "Password123!",
            "company": "Agency B Corp",
        },
    )
    login_b = client.post(
        "/api/auth/login",
        json={"email": "b.admin@agencyb.com", "password": "Password123!"},
    )
    b_headers = {"Authorization": f"Bearer {login_b.json()['access_token']}"}

    # Agency B attempts to match Agency A's lead -> 404
    cross_resp = client.get(
        f"/api/leads/{lead_a['id']}/property-matches",
        headers=b_headers,
    )
    assert cross_resp.status_code == 404


def test_similar_properties_and_search_endpoints(test_client):
    client, _app, _settings, _session_local = test_client

    # Ensure demo properties are seeded for search/similar tests
    client.post("/api/properties/demo/seed")

    # 1. Test search endpoint
    search_resp = client.get("/api/properties/search?city=Bengaluru&property_type=Apartment")
    assert search_resp.status_code == 200
    data = search_resp.json()
    assert "items" in data
    assert "total" in data

    # 2. Test similar properties endpoint
    all_props = client.get("/api/properties").json()["items"]
    assert len(all_props) > 0
    target_prop = all_props[0]

    similar_resp = client.get(f"/api/properties/{target_prop['id']}/similar")
    assert similar_resp.status_code == 200
    similar_data = similar_resp.json()
    assert similar_data["property_id"] == target_prop["id"]
    # Target property itself must not be in similar list
    assert target_prop["id"] not in [p["id"] for p in similar_data["similar_properties"]]


def test_property_matches_refresh_and_activity_logging(test_client):
    client, _app, _settings, _session_local = test_client

    lead = client.post(
        "/api/leads",
        json={"full_name": "Refresh Test Prospect", "preferred_city": "Bengaluru"},
    ).json()

    # Trigger match refresh
    refresh_resp = client.post(f"/api/leads/{lead['id']}/property-matches/refresh")
    assert refresh_resp.status_code == 200

    # Verify that an activity event was logged in the lead's timeline
    details_resp = client.get(f"/api/leads/{lead['id']}/details")
    assert details_resp.status_code == 200
    acts = details_resp.json()["activities"]
    act_types = [a["activity_type"] for a in acts]
    assert "recommendation_refreshed" in act_types
