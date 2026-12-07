from fastapi.testclient import TestClient

from app.services.auth_service import (
    create_access_token,
    hash_password,
    verify_password,
)


def test_password_hashing_and_verification() -> None:
    hashed = hash_password("PropNexaSecret99!")
    assert hashed.startswith("pbkdf2_sha256$")
    assert verify_password("PropNexaSecret99!", hashed) is True
    assert verify_password("WrongPassword", hashed) is False


def test_register_login_and_me_flow(test_client) -> None:
    client = test_client[0]

    # Register a second user in the same agency as conftest ("PropNexa Test Agency") -> sales_rep
    register_resp = client.post(
        "/api/auth/register",
        json={
            "name": "Aarav Mehta",
            "email": "aarav@propnexa.ai",
            "company": "PropNexa Test Agency",
            "password": "strongpassword123",
        },
    )
    assert register_resp.status_code == 201
    reg_data = register_resp.json()
    assert "access_token" not in reg_data
    assert reg_data["message"] == "Account created successfully. Please sign in."
    assert reg_data["user"]["email"] == "aarav@propnexa.ai"
    assert reg_data["user"]["role"] == "sales_rep"

    # Duplicate email fails with 409
    dup_resp = client.post(
        "/api/auth/register",
        json={
            "name": "Aarav Duplicate",
            "email": "aarav@propnexa.ai",
            "company": "PropNexa Realty",
            "password": "strongpassword123",
        },
    )
    assert dup_resp.status_code == 409

    # Login succeeds
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "aarav@propnexa.ai", "password": "strongpassword123"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    # Wrong password returns 401
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "aarav@propnexa.ai", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    # /me succeeds with valid bearer token
    me_resp = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "aarav@propnexa.ai"


def test_expired_and_invalid_tokens_and_protected_endpoints(test_client) -> None:
    client, _app, settings, _ = test_client
    admin_headers = {"Authorization": client.headers["Authorization"]}

    # Health endpoint remains public
    unauth_client = TestClient(client.app)
    assert unauth_client.get("/api/health").status_code == 200

    # Protected business endpoints reject unauthenticated requests
    protected_gets = [
        "/api/auth/me",
        "/api/leads",
        "/api/conversations",
        "/api/appointments",
        "/api/summaries",
        "/api/analytics/overview",
        "/api/knowledge/documents",
    ]
    for path in protected_gets:
        resp = unauth_client.get(path)
        assert resp.status_code == 401, f"Expected 401 for unauthenticated GET {path}"

    assert (
        unauth_client.post(
            "/api/agent/chat",
            json={"session_id": "s1", "message": "Hello"},
        ).status_code
        == 401
    )

    # Invalid token returns 401
    invalid_resp = unauth_client.get(
        "/api/leads", headers={"Authorization": "Bearer invalid.token.here"}
    )
    assert invalid_resp.status_code == 401
    assert "invalid" in invalid_resp.json()["detail"].lower()

    # Expired token returns 401 with session expired message
    expired_token = create_access_token(
        user_id=1,
        email="testadmin@propnexa.ai",
        role="admin",
        settings=settings,
        expires_delta_seconds=-10,
    )
    expired_resp = unauth_client.get(
        "/api/leads", headers={"Authorization": f"Bearer {expired_token}"}
    )
    assert expired_resp.status_code == 401
    assert "expired" in expired_resp.json()["detail"].lower()

    # Admin token works
    assert (
        unauth_client.get("/api/leads", headers=admin_headers).status_code == 200
    )


def test_role_based_access_control(test_client) -> None:
    client = test_client[0]
    admin_headers = {"Authorization": client.headers["Authorization"]}

    # Register a sales_rep user in the same agency as admin ("PropNexa Test Agency")
    rep_reg = client.post(
        "/api/auth/register",
        json={
            "name": "Riya Rep",
            "email": "riya@propnexa.ai",
            "company": "PropNexa Test Agency",
            "password": "reppassword123",
        },
    )
    assert rep_reg.status_code == 201
    rep_id = rep_reg.json()["user"]["id"]
    rep_login = client.post(
        "/api/auth/login",
        json={"email": "riya@propnexa.ai", "password": "reppassword123"},
    )
    assert rep_login.status_code == 200
    rep_headers = {"Authorization": f"Bearer {rep_login.json()['access_token']}"}

    # sales_rep can access standard CRM/analytics endpoints
    assert client.get("/api/leads", headers=rep_headers).status_code == 200
    assert client.get("/api/analytics/overview", headers=rep_headers).status_code == 200

    # sales_rep is forbidden from admin/manager endpoints
    assert client.get("/api/auth/users", headers=rep_headers).status_code == 403
    assert client.post("/api/knowledge/reindex", headers=rep_headers).status_code == 403
    assert (
        client.patch(
            f"/api/auth/users/{rep_id}/role",
            json={"role": "sales_manager"},
            headers=rep_headers,
        ).status_code
        == 403
    )

    # Admin promotes sales_rep to sales_manager
    promote = client.patch(
        f"/api/auth/users/{rep_id}/role",
        json={"role": "sales_manager"},
        headers=admin_headers,
    )
    assert promote.status_code == 200
    assert promote.json()["role"] == "sales_manager"

    # Re-login as sales_manager and verify manager permissions
    mgr_login = client.post(
        "/api/auth/login",
        json={"email": "riya@propnexa.ai", "password": "reppassword123"},
    )
    mgr_headers = {"Authorization": f"Bearer {mgr_login.json()['access_token']}"}
    assert client.get("/api/auth/users", headers=mgr_headers).status_code == 200
    assert client.post("/api/knowledge/reindex", headers=mgr_headers).status_code == 200

    # sales_manager still cannot alter roles (admin-only)
    assert (
        client.patch(
            f"/api/auth/users/{rep_id}/role",
            json={"role": "admin"},
            headers=mgr_headers,
        ).status_code
        == 403
    )
