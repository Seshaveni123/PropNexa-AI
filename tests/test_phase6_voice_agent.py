import base64
from unittest.mock import MagicMock
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import Settings, get_settings
from app.database.session import Base, get_db
from app.main import create_app
from app.models.lead import Lead, LeadActivity
from app.models.entities import ConversationSession, CallSummary, HandoffRequest


class FastMockGeminiClient:
    """Mock Gemini client for deterministic test responses."""

    def __init__(self):
        self._configured = True

    def ensure_configured(self):
        return True

    def generate_with_tools(self, contents, system_instruction, tools):
        # Inspect contents to return mock tool call or response
        user_text = ""
        for c in reversed(contents):
            role = getattr(c, "role", "")
            if role == "user":
                parts = getattr(c, "parts", [])
                for p in parts:
                    if hasattr(p, "text") and p.text:
                        user_text = p.text
                        break
                    # If function response part, provide final text
                    if hasattr(p, "function_response"):
                        mock_res = MagicMock()
                        mock_res.function_calls = []
                        mock_res.candidates = []
                        mock_res.text = "I found verified 3 BHK properties in Whitefield within your budget."
                        return mock_res
                if user_text:
                    break

        lower = user_text.lower()
        mock_res = MagicMock()
        mock_res.candidates = []

        if "vikram" in lower or "rohan" in lower:
            # Return function call for save_or_update_buyer_lead
            fc = MagicMock()
            fc.name = "save_or_update_buyer_lead"
            fc.args = {
                "full_name": "Vikram Malhotra",
                "phone": "+91 98765 43210",
                "preferred_city": "Bengaluru",
                "preferred_locality": "Whitefield",
                "preferred_bhk": "3 BHK",
                "budget_min": 15000000,
                "budget_max": 18000000,
                "purpose": "buy",
            }
            mock_res.function_calls = [fc]
            mock_res.text = ""
            return mock_res

        if "whitefield" in lower or "apartment" in lower:
            # Return function call for search_properties
            fc = MagicMock()
            fc.name = "search_properties"
            fc.args = {"city": "Bengaluru", "locality": "Whitefield", "bhk": "3 BHK"}
            mock_res.function_calls = [fc]
            mock_res.text = ""
            return mock_res

        mock_res.function_calls = []
        mock_res.text = "Hello! I am PropNexa AI Voice Assistant. How can I assist your property search?"
        return mock_res


@pytest.fixture()
def phase6_env(tmp_path):
    db_file = tmp_path / "test_phase6.db"
    engine = create_engine(
        f"sqlite:///{db_file.as_posix()}",
        connect_args={"check_same_thread": False},
        future=True,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    Base.metadata.create_all(bind=engine)

    test_settings = Settings(
        gemini_api_key="mock_test_key",
        database_url=f"sqlite:///{db_file.as_posix()}",
        faiss_index_path=str(tmp_path / "faiss_index"),
        knowledge_base_dir=str(tmp_path / "knowledge_base"),
    )

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_get_settings():
        return test_settings

    mock_gemini = FastMockGeminiClient()

    def override_get_orchestrator():
        from app.services.conversation_manager import ConversationManager
        from app.tools.registry import AgentToolDispatcher
        from app.agents.orchestrator import SalesAgentOrchestrator

        cm = ConversationManager()
        dispatcher = AgentToolDispatcher(conversation_manager=cm, timezone_name="Asia/Kolkata", agency_id=1)
        return SalesAgentOrchestrator(gemini_client=mock_gemini, conversation_manager=cm, tool_dispatcher=dispatcher)

    from app.api.routes import get_orchestrator
    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_get_settings
    app.dependency_overrides[get_orchestrator] = override_get_orchestrator

    client = TestClient(app)

    # 1. Register Agency A Admin
    client.post(
        "/api/auth/register",
        json={
            "email": "agency_a_admin@propnexa.ai",
            "password": "Password123!",
            "name": "Agency A Admin",
            "agency_name": "Agency Alpha",
            "role": "admin",
        },
    )
    login_a = client.post(
        "/api/auth/login",
        json={"email": "agency_a_admin@propnexa.ai", "password": "Password123!"},
    )
    token_a = login_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Seed demo properties for Agency A
    client.post("/api/properties/demo/seed", headers=headers_a)

    # 2. Register Agency B Admin
    client.post(
        "/api/auth/register",
        json={
            "email": "agency_b_admin@propnexa.ai",
            "password": "Password123!",
            "name": "Agency B Admin",
            "agency_name": "Agency Beta",
            "role": "admin",
        },
    )
    login_b = client.post(
        "/api/auth/login",
        json={"email": "agency_b_admin@propnexa.ai", "password": "Password123!"},
    )
    token_b = login_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    return client, headers_a, headers_b, TestingSessionLocal, tmp_path


def test_voice_session_lifecycle_and_transcripts(phase6_env):
    """Test full voice session lifecycle: init, message exchange, completion, duration, and summary."""
    client, headers_a, _headers_b, SessionLocal, _tmp_path = phase6_env
    session_id = "test-voice-session-101"

    # 1. Initialize Voice Session
    init_res = client.post(
        "/api/voice/sessions",
        headers=headers_a,
        json={"session_id": session_id, "metadata": {"device": "Chrome Desktop"}},
    )
    assert init_res.status_code == 201
    init_data = init_res.json()
    assert init_data["session_id"] == session_id
    assert init_data["channel"] == "voice"
    assert init_data["status"] == "in_progress"

    # 2. Send Voice Message
    msg_res = client.post(
        f"/api/voice/sessions/{session_id}/messages",
        headers=headers_a,
        json={"message": "Hello, I am looking for a new apartment."},
    )
    assert msg_res.status_code == 200
    msg_data = msg_res.json()
    assert msg_data["session_id"] == session_id
    assert len(msg_data["reply"]) > 0

    # 3. Retrieve Voice Session Details
    get_res = client.get(f"/api/voice/sessions/{session_id}", headers=headers_a)
    assert get_res.status_code == 200
    assert get_res.json()["session_id"] == session_id
    assert get_res.json()["message_count"] >= 2

    # 4. Complete Voice Session with duration
    complete_res = client.post(
        f"/api/voice/sessions/{session_id}/complete",
        headers=headers_a,
        json={"duration_seconds": 95},
    )
    assert complete_res.status_code == 200
    comp_data = complete_res.json()
    assert comp_data["status"] == "completed"
    assert comp_data["duration_seconds"] == 95

    # 5. Fetch Transcript and verify auto-generated summary
    transcript_res = client.get(f"/api/voice/sessions/{session_id}/transcript", headers=headers_a)
    assert transcript_res.status_code == 200
    t_data = transcript_res.json()
    assert t_data["session_id"] == session_id
    assert t_data["status"] == "completed"
    assert t_data["duration_seconds"] == 95
    assert len(t_data["messages"]) >= 2
    assert t_data["summary"] is not None


def test_voice_agent_property_tool_execution(phase6_env):
    """Test that voice agent executes search_properties and returns embedded properties."""
    client, headers_a, _headers_b, SessionLocal, _tmp_path = phase6_env
    session_id = "test-voice-property-turn"

    # Send voice query asking for Whitefield properties
    msg_res = client.post(
        f"/api/voice/sessions/{session_id}/messages",
        headers=headers_a,
        json={"message": "Find 3 BHK apartments in Whitefield"},
    )
    assert msg_res.status_code == 200
    data = msg_res.json()
    assert "search_properties" in data["tools_used"]
    assert len(data["embedded_properties"]) > 0
    prop = data["embedded_properties"][0]
    assert "price" in prop
    assert "Whitefield" in (prop.get("locality") or "")


def test_voice_buyer_qualification_and_crm_sync(phase6_env):
    """Test conversational buyer qualification via voice turns and syncing to CRM."""
    client, headers_a, _headers_b, SessionLocal, _tmp_path = phase6_env
    session_id = "test-voice-qual-turn"

    msg_res = client.post(
        f"/api/voice/sessions/{session_id}/messages",
        headers=headers_a,
        json={"message": "My name is Vikram, phone 9876543210, looking to buy 3 BHK in Whitefield with budget 1.8 Cr"},
    )
    assert msg_res.status_code == 200
    data = msg_res.json()
    assert "save_or_update_buyer_lead" in data["tools_used"]

    # Verify Lead persisted in CRM
    db = SessionLocal()
    lead = db.query(Lead).filter(Lead.phone_number == "+91 98765 43210").first()
    assert lead is not None
    assert lead.full_name == "Vikram Malhotra"
    assert lead.preferred_city == "Bengaluru"
    assert lead.lead_temperature in {"hot", "warm"}

    # Verify LeadActivity was logged
    act = db.query(LeadActivity).filter(LeadActivity.lead_id == lead.id).first()
    assert act is not None
    assert "AI Assistant" in act.title or "Captured" in act.title
    db.close()


def test_voice_human_handoff(phase6_env):
    """Test transferring a voice session to a human sales representative."""
    client, headers_a, _headers_b, SessionLocal, _tmp_path = phase6_env
    session_id = "test-voice-handoff-sess"

    # Start session
    client.post(
        "/api/voice/sessions",
        headers=headers_a,
        json={"session_id": session_id},
    )

    # Request human handoff
    handoff_res = client.post(
        f"/api/voice/sessions/{session_id}/handoff",
        headers=headers_a,
        json={"reason": "Customer requests price negotiation with senior sales manager", "notes": "High intent buyer"},
    )
    assert handoff_res.status_code == 200
    h_data = handoff_res.json()
    assert h_data["session_id"] == session_id
    assert h_data["status"] in {"assigned", "pending"}
    assert "negotiation" in h_data["reason"].lower()

    # Verify session updated
    sess_res = client.get(f"/api/voice/sessions/{session_id}", headers=headers_a)
    assert sess_res.status_code == 200
    s_data = sess_res.json()
    assert s_data["status"] == "handed_off"
    assert s_data["handoff_status"] in {"assigned", "pending"}


def test_multi_agency_voice_session_isolation(phase6_env):
    """Verify that voice sessions and transcripts are strictly tenant isolated."""
    client, headers_a, headers_b, _SessionLocal, _tmp_path = phase6_env
    session_a = "agency-a-voice-private-001"

    # Agency A creates session
    client.post(
        "/api/voice/sessions",
        headers=headers_a,
        json={"session_id": session_a},
    )

    # Agency B tries to get session A -> 404
    get_res = client.get(f"/api/voice/sessions/{session_a}", headers=headers_b)
    assert get_res.status_code == 404

    # Agency B tries to complete session A -> 404
    comp_res = client.post(f"/api/voice/sessions/{session_a}/complete", headers=headers_b)
    assert comp_res.status_code == 404

    # Agency B tries to get transcript of session A -> 404
    t_res = client.get(f"/api/voice/sessions/{session_a}/transcript", headers=headers_b)
    assert t_res.status_code == 404
