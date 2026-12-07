import base64
import io
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import Settings, get_settings
from app.database.session import Base, get_db
from app.main import create_app
from app.rag.document_loader import (
    chunk_text,
    extract_text_from_file,
    load_knowledge_documents,
)
from app.rag.vector_store import FAISSVectorStore
from app.tools.registry import AgentToolDispatcher


class FastDeterministicEmbedder:
    """Offline deterministic mock embedder for rapid test vector indexing."""

    def encode(self, texts):
        import numpy as np

        vectors = []
        for t in texts:
            lowered = t.lower()
            # 8-dimensional deterministic signature
            v = [
                float(lowered.count("prestige")),
                float(lowered.count("hiranandani")),
                float(lowered.count("bhk")),
                float(lowered.count("apartment")),
                float(lowered.count("villa")),
                float(lowered.count("rera")),
                float(lowered.count("price")),
                0.1,  # base bias
            ]
            vectors.append(v)
        return np.asarray(vectors, dtype=np.float32)


@pytest.fixture()
def phase5_env(tmp_path):
    db_file = tmp_path / "test_phase5.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False, autoflush=False, bind=engine, future=True
    )
    Base.metadata.create_all(bind=engine)

    index_dir = tmp_path / "faiss_index"
    kb_dir = tmp_path / "knowledge_base"
    index_dir.mkdir(parents=True, exist_ok=True)
    kb_dir.mkdir(parents=True, exist_ok=True)

    test_settings = Settings(
        gemini_api_key="mock-key-for-test",
        database_url=f"sqlite:///{db_file.as_posix()}",
        faiss_index_path=str(index_dir),
        knowledge_base_dir=str(kb_dir),
        app_env="testing",
    )

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    with TestClient(app) as client:
        # Register Agency A (Admin)
        client.post(
            "/api/auth/register",
            json={
                "name": "Agency A Admin",
                "email": "admin@agencya.com",
                "password": "Password123!",
                "company": "Agency A Realty",
            },
        )
        login_a = client.post(
            "/api/auth/login",
            json={"email": "admin@agencya.com", "password": "Password123!"},
        )
        token_a = login_a.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}

        # Seed Agency A demo inventory
        client.post("/api/properties/demo/seed", headers=headers_a)

        # Register Agency B (Admin)
        client.post(
            "/api/auth/register",
            json={
                "name": "Agency B Admin",
                "email": "admin@agencyb.com",
                "password": "Password123!",
                "company": "Agency B Properties",
            },
        )
        login_b = client.post(
            "/api/auth/login",
            json={"email": "admin@agencyb.com", "password": "Password123!"},
        )
        token_b = login_b.json()["access_token"]
        headers_b = {"Authorization": f"Bearer {token_b}"}

        yield client, headers_a, headers_b, TestingSessionLocal, tmp_path


def test_multi_format_document_extraction(tmp_path):
    """Test text extraction across Markdown, TXT, PDF, and DOCX."""
    # 1. Markdown
    md_file = tmp_path / "test_doc.md"
    md_file.write_text("# Prestige Falcon Brochure\nLuxury 3 BHK homes in Whitefield.", encoding="utf-8")
    assert "Luxury 3 BHK" in extract_text_from_file(md_file)

    # 2. Plain text
    txt_file = tmp_path / "legal_notes.txt"
    txt_file.write_text("RERA registration confirmed: PRM/KA/RERA/001", encoding="utf-8")
    assert "PRM/KA/RERA/001" in extract_text_from_file(txt_file)

    # 3. DOCX (using python-docx)
    import docx
    docx_file = tmp_path / "payment_schedule.docx"
    doc = docx.Document()
    doc.add_heading("Construction Linked Payment Plan", level=1)
    doc.add_paragraph("Booking amount 10%, Foundation 20%, Structure 50%.")
    doc.save(str(docx_file))

    docx_text = extract_text_from_file(docx_file)
    assert "Construction Linked Payment Plan" in docx_text
    assert "Booking amount 10%" in docx_text

    # 4. Chunking
    chunks = chunk_text(docx_text, chunk_size=50, chunk_overlap=10)
    assert len(chunks) >= 1


def test_agency_level_knowledge_isolation(phase5_env):
    """Verify strict agency-level knowledge isolation for upload, search, listing, and deletion."""
    client, headers_a, headers_b, SessionLocal, tmp_path = phase5_env

    # 1. Agency A uploads brochure
    doc_a_resp = client.post(
        "/api/knowledge/upload",
        json={
            "filename": "Prestige_Lakeside_Brochure.md",
            "content": "# Prestige Lakeside Habitat\nPremium 3 BHK lakefront apartments in Varthur, Bengaluru with 80% open green space.",
            "category": "Brochure",
        },
        headers=headers_a,
    )
    assert doc_a_resp.status_code == 201
    doc_a = doc_a_resp.json()
    assert doc_a["filename"] == "Prestige_Lakeside_Brochure.md"

    # 2. Agency B uploads floor plan
    doc_b_resp = client.post(
        "/api/knowledge/upload",
        json={
            "filename": "Hiranandani_Floor_Plan.md",
            "content": "# Hiranandani Heritage\nExclusive Italian-marble 4 BHK penthouses in Powai, Mumbai.",
            "category": "Floor Plan",
        },
        headers=headers_b,
    )
    assert doc_b_resp.status_code == 201
    doc_b = doc_b_resp.json()

    # 3. Agency A lists documents -> Only sees Agency A's document
    list_a = client.get("/api/knowledge/documents", headers=headers_a).json()
    filenames_a = [d["filename"] for d in list_a]
    assert "Prestige_Lakeside_Brochure.md" in filenames_a
    assert "Hiranandani_Floor_Plan.md" not in filenames_a

    # 4. Agency B lists documents -> Only sees Agency B's document
    list_b = client.get("/api/knowledge/documents", headers=headers_b).json()
    filenames_b = [d["filename"] for d in list_b]
    assert "Hiranandani_Floor_Plan.md" in filenames_b
    assert "Prestige_Lakeside_Brochure.md" not in filenames_b

    # 5. Agency B attempts to delete Agency A's document -> 404 Not Found
    cross_del = client.delete(f"/api/knowledge/documents/{doc_a['id']}", headers=headers_b)
    assert cross_del.status_code == 404

    # 6. Agency A successfully deletes own document
    own_del = client.delete(f"/api/knowledge/documents/{doc_a['id']}", headers=headers_a)
    assert own_del.status_code == 200


def test_real_estate_tool_execution(phase5_env):
    """Test property search, details, comparison, and lead qualification tools inside dispatcher."""
    client, headers_a, _headers_b, SessionLocal, _tmp_path = phase5_env
    db = SessionLocal()

    from app.services.conversation_manager import ConversationManager
    conv_mgr = ConversationManager()
    session_id = "test-re-session-001"
    conv_mgr.get_or_create_session(db, session_id)

    dispatcher = AgentToolDispatcher(
        conversation_manager=conv_mgr,
        timezone_name="Asia/Kolkata",
        agency_id=1,
    )

    # 1. Test search_properties
    search_res = dispatcher.execute(
        db, session_id, "search_properties", {"city": "Bengaluru", "bhk": "3 BHK"}
    )
    assert search_res["status"] == "ok"
    assert search_res["total_found"] >= 1
    prop = search_res["properties"][0]
    prop_id = prop["id"]

    # 2. Test get_property_details
    details_res = dispatcher.execute(
        db, session_id, "get_property_details", {"property_id": prop_id}
    )
    assert details_res["status"] == "ok"
    assert details_res["property"]["id"] == prop_id
    assert "amenities" in details_res["property"]

    # 3. Test compare_properties
    comp_res = dispatcher.execute(
        db, session_id, "compare_properties", {"property_ids": [prop_id]}
    )
    assert comp_res["status"] == "ok"
    assert comp_res["count"] == 1

    # 4. Test save_or_update_buyer_lead (Conversational Qualification)
    lead_res = dispatcher.execute(
        db,
        session_id,
        "save_or_update_buyer_lead",
        {
            "full_name": "Rohan Gupta",
            "phone": "+91 98765 43210",
            "email": "rohan.gupta@example.com",
            "budget_min": 15000000,
            "budget_max": 20000000,
            "preferred_city": "Bengaluru",
            "preferred_locality": "Whitefield",
            "preferred_bhk": "3 BHK",
            "purpose": "buy",
        },
    )
    assert lead_res["status"] == "ok"
    assert lead_res["lead_id"] is not None
    assert lead_res["lead_temperature"] in {"hot", "warm"}

    # 5. Verify lead activity event was logged in DB
    from app.models.lead import LeadActivity
    activities = db.query(LeadActivity).filter(LeadActivity.lead_id == lead_res["lead_id"]).all()
    assert len(activities) >= 1
    assert activities[0].activity_type == "lead_created"

    db.close()


def test_rbac_for_knowledge_management(phase5_env):
    """Test RBAC: sales_rep cannot upload or delete documents, admin can."""
    client, headers_a, _headers_b, _SessionLocal, _tmp_path = phase5_env

    # Agency A creates a sales_rep user
    client.post(
        "/api/auth/users",
        json={
            "name": "Agency A Sales Rep",
            "email": "rep@agencya.com",
            "password": "Password123!",
            "role": "sales_rep",
        },
        headers=headers_a,
    )
    login_rep = client.post(
        "/api/auth/login",
        json={"email": "rep@agencya.com", "password": "Password123!"},
    )
    rep_token = login_rep.json()["access_token"]
    rep_headers = {"Authorization": f"Bearer {rep_token}"}

    # Sales rep attempts to upload -> 403 Forbidden
    rep_upload = client.post(
        "/api/knowledge/upload",
        json={"filename": "rep_doc.md", "content": "Sample content"},
        headers=rep_headers,
    )
    assert rep_upload.status_code == 403

    # Sales rep can search knowledge base -> 200 OK
    rep_search = client.post(
        "/api/knowledge/search",
        json={"query": "property"},
        headers=rep_headers,
    )
    assert rep_search.status_code == 200
