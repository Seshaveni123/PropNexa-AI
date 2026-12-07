from unittest.mock import MagicMock
from fastapi.testclient import TestClient


class _MockPublicGeminiClient:
    def ensure_configured(self):
        return True

    def generate_with_tools(self, contents, system_instruction, tools):
        for c in reversed(contents):
            if getattr(c, "role", "") == "user":
                for p in getattr(c, "parts", []):
                    if hasattr(p, "function_response"):
                        res = MagicMock()
                        res.function_calls = []
                        res.candidates = []
                        res.text = "Here are the verified published properties matching your request."
                        return res
                    if hasattr(p, "text") and p.text:
                        fc = MagicMock()
                        fc.name = "search_properties"
                        fc.args = {"city": "Hyderabad"}
                        res = MagicMock()
                        res.function_calls = [fc]
                        res.candidates = []
                        res.text = ""
                        return res
        res = MagicMock()
        res.function_calls = []
        res.candidates = []
        res.text = "Welcome to PropNexa Property Discovery!"
        return res


def _create_admin_property(client: TestClient, payload: dict) -> dict:
    resp = client.post("/api/properties", json=payload)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _register_and_login_buyer(
    unauth_client: TestClient,
    name: str,
    email: str,
    password: str = "BuyerPass2026!",
) -> tuple[dict, str]:
    reg = unauth_client.post(
        "/api/auth/buyer/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg.status_code == 201, reg.text
    reg_body = reg.json()
    assert "access_token" not in reg_body
    assert reg_body["user"]["role"] == "buyer"

    login = unauth_client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    login_body = login.json()
    return login_body["user"], login_body["access_token"]


def test_public_marketplace_visibility_and_filtering(test_client) -> None:
    admin_client, app, _, _ = test_client
    unauth = TestClient(app)

    pub_buy = _create_admin_property(
        admin_client,
        {
            "property_title": "3 BHK Veranda Residence",
            "project_name": "Oakridge Greens",
            "property_type": "Apartment",
            "listing_purpose": "buy",
            "property_category": "residential",
            "bhk": "3 BHK",
            "bathrooms": 3,
            "built_up_area": 1850,
            "price": 14500000,
            "city": "Bengaluru",
            "locality": "Whitefield",
            "amenities": ["Clubhouse", "Pool"],
            "possession_status": "Ready to Move",
            "property_status": "Available",
            "featured": True,
            "is_published": True,
            "is_demo": False,
        },
    )
    pub_rent = _create_admin_property(
        admin_client,
        {
            "property_title": "Commercial Tech Suite Indiranagar",
            "project_name": "Metro Hub Plaza",
            "property_type": "Office Space",
            "listing_purpose": "rent",
            "property_category": "commercial",
            "built_up_area": 2400,
            "price": 165000,
            "city": "Bengaluru",
            "locality": "Indiranagar",
            "amenities": ["Backup Power", "Parking"],
            "possession_status": "Ready to Move",
            "property_status": "Available",
            "featured": False,
            "is_published": True,
            "is_demo": False,
        },
    )
    draft_prop = _create_admin_property(
        admin_client,
        {
            "property_title": "Secret Unlisted Penthouse",
            "project_name": "Private Tower",
            "property_type": "Penthouse",
            "listing_purpose": "buy",
            "property_category": "residential",
            "bhk": "4 BHK",
            "built_up_area": 3600,
            "price": 45000000,
            "city": "Mumbai",
            "locality": "Worli",
            "amenities": ["Private Lift"],
            "possession_status": "Ready to Move",
            "property_status": "Available",
            "featured": True,
            "is_published": False,
            "is_demo": False,
        },
    )

    home = unauth.get("/api/public/marketplace/home")
    assert home.status_code == 200, home.text
    home_data = home.json()
    assert home_data["agency"]["agency_name"] == "PropNexa Test Agency"
    featured_ids = {p["id"] for p in home_data["featured_properties"]}
    assert pub_buy["id"] in featured_ids
    assert draft_prop["id"] not in featured_ids

    # Public search returns only approved + published listings
    all_pub = unauth.get("/api/public/properties")
    assert all_pub.status_code == 200
    all_ids = {p["id"] for p in all_pub.json()["items"]}
    assert pub_buy["id"] in all_ids
    assert pub_rent["id"] in all_ids
    assert draft_prop["id"] not in all_ids

    # Filtering by listing_purpose and property_category
    rent_res = unauth.get("/api/public/properties?listing_purpose=rent&property_category=commercial")
    assert rent_res.status_code == 200
    rent_ids = {p["id"] for p in rent_res.json()["items"]}
    assert rent_ids == {pub_rent["id"]}

    # Unpublished property is inaccessible publicly
    assert unauth.get(f"/api/public/properties/{draft_prop['id']}").status_code == 404
    detail = unauth.get(f"/api/public/properties/{pub_buy['id']}")
    assert detail.status_code == 200
    assert detail.json()["property"]["id"] == pub_buy["id"]


def test_buyer_rbac_isolation_and_full_marketplace_e2e(test_client) -> None:
    admin_client, app, _, _ = test_client
    unauth = TestClient(app)

    # Admin seeds one published property
    prop = _create_admin_property(
        admin_client,
        {
            "property_title": "3 BHK Jubilee Garden Flat",
            "project_name": "Jubilee Enclave",
            "property_type": "Apartment",
            "listing_purpose": "buy",
            "property_category": "residential",
            "bhk": "3 BHK",
            "bathrooms": 3,
            "built_up_area": 1720,
            "price": 7800000,
            "city": "Hyderabad",
            "locality": "Kondapur",
            "amenities": ["Parking", "Gym", "Park"],
            "possession_status": "Ready to Move",
            "property_status": "Available",
            "featured": True,
            "is_published": True,
            "is_demo": False,
        },
    )

    # 1. Register & login Buyer 1 and Buyer 2 on the single agency
    buyer1, token1 = _register_and_login_buyer(unauth, "Rohan Verma", "rohan.buyer@example.com")
    buyer2, token2 = _register_and_login_buyer(unauth, "Meera Nair", "meera.buyer@example.com")
    h1 = {"Authorization": f"Bearer {token1}"}
    h2 = {"Authorization": f"Bearer {token2}"}

    admin_me = admin_client.get("/api/auth/me").json()
    assert buyer1["agency_id"] == admin_me["agency_id"]
    assert buyer2["agency_id"] == admin_me["agency_id"]

    # 2. Strict RBAC: Buyer receives 403 Forbidden on private Admin / CRM APIs
    for forbidden_get in (
        "/api/leads",
        "/api/properties",
        "/api/properties/pending-approvals",
        "/api/analytics/overview",
        "/api/integrations",
        "/api/auth/users",
        "/api/auth/agency",
    ):
        resp = unauth.get(forbidden_get, headers=h1)
        assert resp.status_code == 403, f"Expected 403 on {forbidden_get}, got {resp.status_code}"

    assert (
        unauth.post(f"/api/properties/{prop['id']}/approve", headers=h1).status_code
        == 403
    )
    # Admin cannot use buyer-only endpoints
    assert admin_client.get("/api/buyer/overview").status_code == 403

    # 3. Buyer 1 saves property & saves search
    save_resp = unauth.post(f"/api/buyer/saved-properties/{prop['id']}", headers=h1)
    assert save_resp.status_code == 201
    search_resp = unauth.post(
        "/api/buyer/searches",
        headers=h1,
        json={"title": "Hyd 3BHK under 80L", "query_text": "Hyderabad", "filters": {"max_price": 8000000}},
    )
    assert search_resp.status_code == 201
    search_id = search_resp.json()["id"]

    # Buyer 2 does not see Buyer 1's saved items or searches, and cannot delete them
    assert unauth.get("/api/buyer/saved-properties", headers=h2).json() == []
    assert unauth.get("/api/buyer/searches", headers=h2).json() == []
    assert unauth.delete(f"/api/buyer/searches/{search_id}", headers=h2).status_code == 404

    # 4. Buyer 1 submits Enquiry and Site Visit
    enq_resp = unauth.post(
        "/api/public/enquiries",
        headers=h1,
        json={
            "property_id": prop["id"],
            "enquiry_type": "enquiry",
            "full_name": "Rohan Verma",
            "email": "rohan.buyer@example.com",
            "phone_number": "+919876500011",
            "message": "Interested in floor plan and RERA certificate.",
        },
    )
    assert enq_resp.status_code == 201, enq_resp.text

    visit_resp = unauth.post(
        "/api/public/site-visits",
        headers=h1,
        json={
            "property_id": prop["id"],
            "full_name": "Rohan Verma",
            "email": "rohan.buyer@example.com",
            "phone_number": "+919876500011",
            "scheduled_date": "2026-12-20",
            "scheduled_time": "10:30",
            "notes": "Morning site tour with family.",
        },
    )
    assert visit_resp.status_code == 201, visit_resp.text

    # Verify records exist in Buyer 1 Portal AND Admin CRM
    buyer_enquiries = unauth.get("/api/buyer/enquiries", headers=h1).json()
    assert len(buyer_enquiries) >= 1
    assert any(e["interested_property_id"] == prop["id"] for e in buyer_enquiries)

    buyer_visits = unauth.get("/api/buyer/appointments", headers=h1).json()
    assert len(buyer_visits) == 1
    assert buyer_visits[0]["property_id"] == prop["id"]

    admin_leads = admin_client.get("/api/leads").json()
    assert any(l["phone_number"] == "+919876500011" for l in admin_leads)
    admin_appts = admin_client.get("/api/appointments").json()
    assert any(a["property_id"] == prop["id"] and a["scheduled_time"] == "10:30" for a in admin_appts)

    # 5. Owner submits a property -> enters pending queue -> hidden publicly -> approved -> goes live
    sub_resp = unauth.post(
        "/api/public/property-submissions",
        headers=h1,
        json={
            "property_title": "Owner Villa Jubilee Hills",
            "project_name": "Hilltop Courtyard",
            "property_type": "Villa",
            "listing_purpose": "buy",
            "bhk": "4 BHK",
            "bathrooms": 4,
            "built_up_area": 3200,
            "price": 32000000,
            "city": "Hyderabad",
            "locality": "Jubilee Hills",
            "possession_status": "Ready to Move",
            "owner_name": "Rohan Verma",
            "owner_email": "rohan.buyer@example.com",
            "owner_phone": "+919876500011",
        },
    )
    assert sub_resp.status_code == 201, sub_resp.text
    sub_prop = sub_resp.json()
    assert sub_prop["approval_status"] == "pending"
    assert sub_prop["is_published"] is False

    # Hidden publicly while pending
    pub_before = unauth.get("/api/public/properties").json()["items"]
    assert all(p["id"] != sub_prop["id"] for p in pub_before)
    assert unauth.get(f"/api/public/properties/{sub_prop['id']}").status_code == 404

    # Visible in Buyer 1 submissions & Admin pending-approvals
    buyer_subs = unauth.get("/api/buyer/submissions", headers=h1).json()
    assert any(p["id"] == sub_prop["id"] and p["approval_status"] == "pending" for p in buyer_subs)
    pending_admin = admin_client.get("/api/properties/pending-approvals").json()
    assert any(p["id"] == sub_prop["id"] for p in pending_admin)

    # Admin approves & publishes
    approved = admin_client.post(f"/api/properties/{sub_prop['id']}/approve?publish=true")
    assert approved.status_code == 200, approved.text
    assert approved.json()["approval_status"] == "approved"
    assert approved.json()["is_published"] is True

    # Immediately visible publicly
    pub_after = unauth.get("/api/public/properties").json()["items"]
    assert any(p["id"] == sub_prop["id"] for p in pub_after)

    # 6. Public AI Chat & Voice discovery (no auth required, customer scoped)
    from app.api.routes import get_orchestrator
    from app.agents.orchestrator import SalesAgentOrchestrator
    from app.services.conversation_manager import ConversationManager
    from app.tools.registry import AgentToolDispatcher

    cm = ConversationManager()
    dispatcher = AgentToolDispatcher(conversation_manager=cm, timezone_name="Asia/Kolkata", agency_id=admin_me["agency_id"])
    app.dependency_overrides[get_orchestrator] = lambda: SalesAgentOrchestrator(
        gemini_client=_MockPublicGeminiClient(),
        conversation_manager=cm,
        tool_dispatcher=dispatcher,
    )

    chat_resp = unauth.post(
        "/api/public/ai/chat",
        json={"session_id": "pub-e2e-1", "message": "Show me 3 BHK homes in Hyderabad"},
    )
    assert chat_resp.status_code == 200, chat_resp.text
    assert "reply" in chat_resp.json()

    voice_sess = unauth.post("/api/public/voice/sessions", json={"session_id": "pub-voice-1"})
    assert voice_sess.status_code in (200, 201), voice_sess.text
    voice_msg = unauth.post(
        "/api/public/voice/sessions/pub-voice-1/messages",
        json={"message": "What properties are in Hyderabad?"},
    )
    assert voice_msg.status_code == 200, voice_msg.text
    assert "reply" in voice_msg.json()

    # Verify customer tool scoping blocks internal CRM / analytics tools
    from app.database.session import SessionLocal
    db_gen = app.dependency_overrides[__import__("app.database.session", fromlist=["get_db"]).get_db]()
    db_sess = next(db_gen)
    try:
        scoped_dispatcher = AgentToolDispatcher(
            conversation_manager=cm,
            timezone_name="Asia/Kolkata",
            agency_id=admin_me["agency_id"],
            user_role="public",
        )
        blocked_res = scoped_dispatcher.execute(
            db=db_sess,
            session_id="pub-test",
            tool_name="get_sales_overview_analytics",
            arguments={},
        )
        assert "restricted" in str(blocked_res).lower() or "error" in blocked_res
    finally:
        db_sess.close()


def test_separated_user_and_admin_portals_e2e(test_client) -> None:
    admin_client, app, _, _ = test_client
    unauth = TestClient(app)

    # Seed published property for booking & enquiry tests
    prop = _create_admin_property(
        admin_client,
        {
            "property_title": "4 BHK Lakeview Sky Villa",
            "project_name": "Azure Crest",
            "property_type": "Villa",
            "listing_purpose": "buy",
            "property_category": "residential",
            "bhk": "4 BHK",
            "bathrooms": 4,
            "built_up_area": 2800,
            "price": 24000000,
            "city": "Hyderabad",
            "locality": "Kokapet",
            "amenities": ["Clubhouse", "Pool"],
            "possession_status": "Ready to Move",
            "property_status": "Available",
            "featured": True,
            "is_published": True,
            "is_demo": False,
        },
    )

    # 1. Public customer actions require authentication (401 when anonymous)
    assert (
        unauth.post(
            "/api/public/enquiries",
            json={
                "property_id": prop["id"],
                "full_name": "Anon Visitor",
                "phone_number": "+919900001122",
            },
        ).status_code
        == 401
    )
    assert (
        unauth.post(
            "/api/public/site-visits",
            json={
                "property_id": prop["id"],
                "full_name": "Anon Visitor",
                "phone_number": "+919900001122",
                "scheduled_date": "2026-12-22",
                "scheduled_time": "11:00",
            },
        ).status_code
        == 401
    )
    assert (
        unauth.post(
            "/api/public/property-submissions",
            json={
                "property_title": "Anon Villa",
                "property_type": "Villa",
                "listing_purpose": "buy",
                "price": 12000000,
                "city": "Pune",
                "locality": "Baner",
                "owner_name": "Anon",
                "owner_email": "anon@example.com",
                "owner_phone": "+919900001122",
            },
        ).status_code
        == 401
    )

    # 2. User registration (/api/auth/user/register) creates buyer with no token (redirect to login)
    reg = unauth.post(
        "/api/auth/user/register",
        json={
            "name": "Kavya Reddy",
            "email": "kavya.user@example.com",
            "password": "UserPass2026!",
        },
    )
    assert reg.status_code == 201, reg.text
    assert "access_token" not in reg.json()
    assert reg.json()["user"]["role"] == "buyer"

    # Cross-portal rejection: User cannot log in on /api/auth/admin/login
    wrong_admin = unauth.post(
        "/api/auth/admin/login",
        json={"email": "kavya.user@example.com", "password": "UserPass2026!"},
    )
    assert wrong_admin.status_code == 403

    # Admin cannot log in on /api/auth/user/login
    admin_me = admin_client.get("/api/auth/me").json()
    wrong_user = unauth.post(
        "/api/auth/user/login",
        json={"email": admin_me["email"], "password": "TestPassword123"},
    )
    assert wrong_user.status_code == 403

    # Correct User login on /api/auth/user/login succeeds
    user_login = unauth.post(
        "/api/auth/user/login",
        json={"email": "kavya.user@example.com", "password": "UserPass2026!"},
    )
    assert user_login.status_code == 200, user_login.text
    user_headers = {"Authorization": f"Bearer {user_login.json()['access_token']}"}

    # Forgot password endpoint handles valid buyer email safely
    forgot_resp = unauth.post(
        "/api/auth/forgot-password",
        json={"email": "kavya.user@example.com"},
    )
    assert forgot_resp.status_code == 200
    assert forgot_resp.json()["success"] is True

    # 3. Booking lifecycle: User books -> Pending -> Admin confirms -> Admin completes
    visit = unauth.post(
        "/api/public/site-visits",
        headers=user_headers,
        json={
            "property_id": prop["id"],
            "full_name": "Kavya Reddy",
            "email": "kavya.user@example.com",
            "phone_number": "+919876543210",
            "scheduled_date": "2026-12-25",
            "scheduled_time": "14:00",
            "notes": "Want to inspect Vaastu and clubhouse.",
        },
    )
    assert visit.status_code == 201, visit.text
    visit_id = visit.json()["id"]
    assert visit.json()["status"] == "Pending"

    confirmed = admin_client.post(f"/api/appointments/{visit_id}/confirm")
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "Confirmed"

    buyer_appts = unauth.get("/api/buyer/appointments", headers=user_headers).json()
    assert any(a["id"] == visit_id and a["status"] == "Confirmed" for a in buyer_appts)

    completed = admin_client.post(f"/api/appointments/{visit_id}/complete", json={"reason": "Visited site"})
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "Completed"

    # 4. Rent property submission -> CRM sync + Request Info -> Approve
    rent_sub = unauth.post(
        "/api/public/property-submissions",
        headers=user_headers,
        json={
            "property_title": "3 BHK Penthouse for Rent Gachibowli",
            "project_name": "Skyline One",
            "property_type": "Apartment",
            "listing_purpose": "rent",
            "bhk": "3 BHK",
            "bathrooms": 3,
            "built_up_area": 1900,
            "price": 55000,
            "city": "Hyderabad",
            "locality": "Gachibowli",
            "possession_status": "Ready to Move",
            "owner_name": "Kavya Reddy",
            "owner_email": "kavya.user@example.com",
            "owner_phone": "+919876543210",
        },
    )
    assert rent_sub.status_code == 201, rent_sub.text
    rent_prop_id = rent_sub.json()["id"]

    # Request Info status stays in Admin approvals & shows in buyer submissions
    req_info = admin_client.post(
        f"/api/properties/{rent_prop_id}/request-info",
        json={"reason": "Please attach society NOC copy."},
    )
    assert req_info.status_code == 200, req_info.text
    assert req_info.json()["approval_status"] == "info_requested"
    assert any(p["id"] == rent_prop_id for p in admin_client.get("/api/properties/pending-approvals").json())

    # Admin approves rent listing
    app_rent = admin_client.post(f"/api/properties/{rent_prop_id}/approve?publish=true")
    assert app_rent.status_code == 200
    assert app_rent.json()["is_published"] is True

    # 5. Admin Overview (14 KPIs) & Registered Customers Inspection
    admin_overview = admin_client.get("/api/admin/overview")
    assert admin_overview.status_code == 200, admin_overview.text
    ov = admin_overview.json()
    expected_keys = {
        "total_properties",
        "published_properties",
        "pending_property_approvals",
        "total_registered_users",
        "new_users",
        "total_enquiries",
        "new_leads",
        "hot_leads",
        "warm_leads",
        "cold_leads",
        "pending_bookings",
        "upcoming_site_visits",
        "submitted_for_sale",
        "submitted_for_rent",
    }
    assert expected_keys.issubset(set(ov.keys()))
    assert ov["submitted_for_rent"] >= 1
    assert ov["total_registered_users"] >= 1

    customers_resp = admin_client.get("/api/admin/customers?search=Kavya")
    assert customers_resp.status_code == 200, customers_resp.text
    customers = customers_resp.json()
    assert len(customers) == 1
    assert customers[0]["submissions_count"] >= 1
    assert customers[0]["bookings_count"] >= 1

    detail_resp = admin_client.get(f"/api/admin/customers/{customers[0]['id']}")
    assert detail_resp.status_code == 200, detail_resp.text
    detail = detail_resp.json()
    assert detail["user"]["email"] == "kavya.user@example.com"
    assert len(detail["submissions"]) >= 1
    assert len(detail["bookings"]) >= 1

    # Strict RBAC: Buyer cannot access /api/admin/* endpoints
    assert unauth.get("/api/admin/overview", headers=user_headers).status_code == 403
    assert unauth.get("/api/admin/customers", headers=user_headers).status_code == 403
