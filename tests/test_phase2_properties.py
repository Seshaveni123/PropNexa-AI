import base64
import sqlite3
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient


def _register_and_login(
    client: TestClient, name: str, email: str, company: str, password: str = "PropNexa2026!"
) -> tuple[dict, str]:
    reg = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "company": company, "password": password},
    )
    assert reg.status_code == 201, reg.text
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    body = login.json()
    return body["user"], body["access_token"]


def test_multi_agency_isolation_and_property_crud(test_client) -> None:
    client = test_client[0]

    # Agency A admin
    user_a, token_a = _register_and_login(
        client, "Asha Admin", "asha@agencya.in", "Skyline Realty"
    )
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Agency B admin
    user_b, token_b = _register_and_login(
        client, "Vikram Admin", "vikram@agencyb.in", "Apex Estates"
    )
    headers_b = {"Authorization": f"Bearer {token_b}"}

    assert user_a["agency_id"] != user_b["agency_id"]
    assert user_a["role"] == "admin"
    assert user_b["role"] == "admin"

    # Unauthenticated access rejected
    unauth = TestClient(client.app)
    assert unauth.get("/api/properties").status_code == 401
    assert unauth.get("/api/properties/summary").status_code == 401

    # Agency A creates a property
    create_resp = client.post(
        "/api/properties",
        headers=headers_a,
        json={
            "property_title": "3 BHK Luxury Sky Deck",
            "project_name": "Skyline Crest",
            "developer_name": "Skyline Builders",
            "property_type": "Apartment",
            "bhk": "3 BHK",
            "built_up_area": 1800,
            "carpet_area": 1350,
            "price": 17500000,
            "city": "Bengaluru",
            "locality": "Indiranagar",
            "amenities": ["Clubhouse", "Pool"],
            "possession_status": "Ready to Move",
            "rera_number": "PRM/KA/RERA/TEST/101",
            "property_status": "Available",
            "is_demo": False,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    prop_a = create_resp.json()
    prop_a_id = prop_a["id"]
    assert prop_a["agency_id"] == user_a["agency_id"]
    assert prop_a["is_demo"] is False
    assert prop_a["price_per_sqft"] == round(17500000 / 1800, 2)

    # Agency B CANNOT view, update, or delete Agency A's property
    assert (
        client.get(f"/api/properties/{prop_a_id}", headers=headers_b).status_code == 404
    )
    assert (
        client.put(
            f"/api/properties/{prop_a_id}",
            headers=headers_b,
            json={"price": 100},
        ).status_code
        == 404
    )
    assert (
        client.delete(f"/api/properties/{prop_a_id}", headers=headers_b).status_code
        == 404
    )
    assert client.get("/api/properties", headers=headers_b).json()["total"] == 0

    # Agency A updates and deletes its own property
    upd = client.put(
        f"/api/properties/{prop_a_id}",
        headers=headers_a,
        json={"property_status": "Sold", "price": 18000000},
    )
    assert upd.status_code == 200
    assert upd.json()["property_status"] == "Sold"

    summary = client.get("/api/properties/summary", headers=headers_a).json()
    assert summary["total_properties"] == 1
    assert summary["sold_properties"] == 1
    assert summary["verified_properties"] == 1

    del_resp = client.delete(f"/api/properties/{prop_a_id}", headers=headers_a)
    assert del_resp.status_code == 200
    assert (
        client.get(f"/api/properties/{prop_a_id}", headers=headers_a).status_code == 404
    )


def test_property_filters_sorting_pagination_and_demo_seed(test_client) -> None:
    client = test_client[0]
    _user, token = _register_and_login(
        client, "Seed Admin", "seed@propnexa.in", "Metro Homes"
    )
    headers = {"Authorization": f"Bearer {token}"}

    seed = client.post("/api/properties/demo/seed", headers=headers)
    assert seed.status_code == 201
    assert len(seed.json()) == 6
    assert all(p["is_demo"] is True for p in seed.json())

    # Search by city / locality
    blr = client.get("/api/properties?search=Whitefield", headers=headers).json()
    assert blr["total"] == 1
    assert blr["items"][0]["city"] == "Bengaluru"

    # Filter by property_type & possession_status
    villas = client.get(
        "/api/properties?property_type=Villa&possession_status=Under%20Construction",
        headers=headers,
    ).json()
    assert villas["total"] == 1
    assert villas["items"][0]["city"] == "Pune"

    # Price sorting & pagination
    page1 = client.get(
        "/api/properties?sort_by=price&sort_order=asc&page=1&page_size=2",
        headers=headers,
    ).json()
    assert page1["total"] == 6
    assert page1["total_pages"] == 3
    assert len(page1["items"]) == 2
    assert page1["items"][0]["price"] <= page1["items"][1]["price"]

    # Invalid price filter
    bad_range = client.get(
        "/api/properties?min_price=50000000&max_price=1000000", headers=headers
    )
    assert bad_range.status_code == 400


def test_property_role_permissions_validation_and_images(test_client) -> None:
    client = test_client[0]
    _admin, admin_token = _register_and_login(
        client, "Role Admin", "roleadmin@propnexa.in", "Role Realty"
    )
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    # Second user in SAME agency becomes sales_rep
    rep_user, rep_token = _register_and_login(
        client, "Sam Rep", "samrep@propnexa.in", "Role Realty"
    )
    rep_headers = {"Authorization": f"Bearer {rep_token}"}
    assert rep_user["role"] == "sales_rep"

    # sales_rep cannot create or seed properties
    assert (
        client.post("/api/properties/demo/seed", headers=rep_headers).status_code == 403
    )
    assert (
        client.post(
            "/api/properties",
            headers=rep_headers,
            json={
                "property_title": "Rep Attempt",
                "project_name": "Proj",
                "property_type": "Apartment",
                "price": 5000000,
                "city": "Pune",
                "locality": "Kharadi",
            },
        ).status_code
        == 403
    )

    # Admin creates property, then tests invalid payload (carpet > built_up)
    bad_area = client.post(
        "/api/properties",
        headers=admin_headers,
        json={
            "property_title": "Invalid Area Unit",
            "project_name": "Proj",
            "property_type": "Apartment",
            "built_up_area": 1000,
            "carpet_area": 1200,
            "price": 5000000,
            "city": "Pune",
            "locality": "Kharadi",
        },
    )
    assert bad_area.status_code == 422

    prop = client.post(
        "/api/properties",
        headers=admin_headers,
        json={
            "property_title": "2 BHK Garden Flat",
            "project_name": "Oakwood",
            "property_type": "Apartment",
            "bhk": "2 BHK",
            "built_up_area": 1200,
            "carpet_area": 900,
            "price": 9500000,
            "city": "Pune",
            "locality": "Kharadi",
        },
    ).json()
    pid = prop["id"]

    # sales_rep CAN view property
    assert client.get(f"/api/properties/{pid}", headers=rep_headers).status_code == 200

    # Promote rep to sales_manager -> can update & upload images, but NOT delete
    client.patch(
        f"/api/auth/users/{rep_user['id']}/role",
        headers=admin_headers,
        json={"role": "sales_manager"},
    )
    _, mgr_token = _register_and_login(
        client, "Mgr Login", "mgr2@propnexa.in", "Other"
    )  # unrelated
    mgr_login = client.post(
        "/api/auth/login",
        json={"email": "samrep@propnexa.in", "password": "PropNexa2026!"},
    )
    mgr_headers = {"Authorization": f"Bearer {mgr_login.json()['access_token']}"}
    assert (
        client.put(
            f"/api/properties/{pid}",
            headers=mgr_headers,
            json={"featured": True},
        ).status_code
        == 200
    )
    assert client.delete(f"/api/properties/{pid}", headers=mgr_headers).status_code == 403

    # Image validation: reject unsupported MIME and oversized payload, accept valid PNG
    bad_mime = client.post(
        f"/api/properties/{pid}/images",
        headers=mgr_headers,
        json={
            "filename": "anim.gif",
            "mime_type": "image/gif",
            "content_base64": base64.b64encode(b"GIF89a").decode("ascii"),
        },
    )
    assert bad_mime.status_code == 400

    oversized = client.post(
        f"/api/properties/{pid}/images",
        headers=mgr_headers,
        json={
            "filename": "huge.png",
            "mime_type": "image/png",
            "content_base64": base64.b64encode(b"x" * (5 * 1024 * 1024 + 10)).decode(
                "ascii"
            ),
        },
    )
    assert oversized.status_code == 413

    valid_png = base64.b64encode(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR").decode("ascii")
    ok_img = client.post(
        f"/api/properties/{pid}/images",
        headers=mgr_headers,
        json={
            "filename": "floorplan.png",
            "mime_type": "image/png",
            "content_base64": valid_png,
            "caption": "Floor plan",
            "is_primary": True,
        },
    )
    assert ok_img.status_code == 201
    img_url = ok_img.json()["image_url"]
    assert client.get(img_url).status_code == 200


def test_alembic_migration_preserves_existing_users(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "legacy_PropNexa.db"
    conn = sqlite3.connect(db_file)
    conn.execute(
        "CREATE TABLE users (id INTEGER PRIMARY KEY, email VARCHAR(255) NOT NULL, "
        "password_hash VARCHAR(255) NOT NULL, name VARCHAR(120) NOT NULL, "
        "company VARCHAR(160) NOT NULL, role VARCHAR(32) NOT NULL, created_at DATETIME NOT NULL)"
    )
    conn.execute(
        "INSERT INTO users (id, email, password_hash, name, company, role, created_at) "
        "VALUES (1, 'legacy@realty.in', 'hash', 'Legacy User', 'Legacy Realty', 'admin', '2026-01-01 00:00:00')"
    )
    conn.commit()
    conn.close()

    backend_dir = Path(__file__).resolve().parents[1] / "backend"
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")

    # Clear cached settings so Alembic picks up temp DATABASE_URL
    from app.config import get_settings

    get_settings.cache_clear()
    try:
        alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")
        command.upgrade(alembic_cfg, "head")

        conn = sqlite3.connect(db_file)
        user_row = conn.execute(
            "SELECT id, email, agency_id FROM users WHERE id = 1"
        ).fetchone()
        assert user_row is not None
        assert user_row[1] == "legacy@realty.in"
        assert user_row[2] is not None
        tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert {"agencies", "properties", "property_images"}.issubset(tables)
        conn.close()

        # Verify clean downgrade
        command.downgrade(alembic_cfg, "base")
        conn = sqlite3.connect(db_file)
        tables_after = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert "properties" not in tables_after
        assert "agencies" not in tables_after
        assert conn.execute("SELECT email FROM users WHERE id = 1").fetchone()[0] == "legacy@realty.in"
        conn.close()
    finally:
        get_settings.cache_clear()
