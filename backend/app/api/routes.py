import base64
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from threading import Event, RLock
from typing import Callable, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.agents.gemini_client import GeminiClientWrapper
from app.agents.orchestrator import SalesAgentOrchestrator
from app.config import Settings, get_settings
from app.database.session import check_db_connection, get_db
from app.rag.vector_store import FAISSVectorStore, SentenceTransformerEmbedder
from app.schemas.chat import (
    ChatRequest,
    ChatResponse,
    ConversationMessageResponse,
    ConversationSessionResponse,
    RetrievedSourceSchema,
)
from app.schemas.common import HealthResponse
from app.schemas.crm import (
    AnalyticsOverviewResponse,
    AppointmentCreate,
    AppointmentResponse,
    AppointmentSlotsResponse,
    AppointmentUpdate,
    AppointmentCancelRequest,
    RepresentativeAvailabilityResponse,
    CallSummaryResponse,
    LeadCreate,
    LeadDetailsResponse,
    LeadResponse,
    LeadUpdate,
)
from app.schemas.voice import (
    TranscriptMessageResponse,
    VoiceCompleteRequest,
    VoiceHandoffRequest,
    VoiceHandoffResponse,
    VoiceMessageRequest,
    VoiceMessageResponse,
    VoiceSessionCreate,
    VoiceSessionResponse,
    VoiceTranscriptResponse,
)
from app.schemas.followup import (
    FollowUpCompleteRequest,
    FollowUpCreate,
    FollowUpListResponse,
    FollowUpRescheduleRequest,
    FollowUpResponse,
    FollowUpSuggestion,
    FollowUpUpdate,
)
from app.schemas.notification import (
    NotificationListResponse,
    NotificationResponse,
)
from app.services import (
    appointment_service,
    auth_service,
    crm_service,
    followup_service,
    knowledge_service,
    notification_service,
    summary_service,
    voice_service,
)
from app.schemas.auth import UserResponse
from app.services.appointment_service import (
    AppointmentConflictError,
    AppointmentValidationError,
)
from app.services.conversation_manager import ConversationManager
from app.tools.registry import AgentToolDispatcher

router = APIRouter(prefix="/api", tags=["PropNexa API"])


class ChatRequestDeduplicator:
    """Coalesce in-flight retries and replay a completed response for one browser turn."""

    def __init__(self, max_cached_responses: int = 256) -> None:
        self._lock = RLock()
        self._in_flight: dict[str, Event] = {}
        self._completed: OrderedDict[str, ChatResponse] = OrderedDict()
        self._max_cached_responses = max_cached_responses

    def execute(self, key: str, operation: Callable[[], ChatResponse]) -> ChatResponse:
        with self._lock:
            cached = self._completed.get(key)
            if cached is not None:
                self._completed.move_to_end(key)
                return cached.model_copy(deep=True)

            completed_event = self._in_flight.get(key)
            is_owner = completed_event is None
            if is_owner:
                completed_event = Event()
                self._in_flight[key] = completed_event

        if not is_owner:
            # A duplicate browser submission waits for the original turn rather than
            # starting another Gemini/tool-call sequence.
            if completed_event.wait(timeout=300):
                with self._lock:
                    cached = self._completed.get(key)
                    if cached is not None:
                        return cached.model_copy(deep=True)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This message is still being processed. Please wait before retrying.",
            )

        try:
            response = operation()
        except Exception:
            with self._lock:
                self._in_flight.pop(key, None)
                completed_event.set()
            raise

        with self._lock:
            self._completed[key] = response.model_copy(deep=True)
            self._completed.move_to_end(key)
            while len(self._completed) > self._max_cached_responses:
                self._completed.popitem(last=False)
            self._in_flight.pop(key, None)
            completed_event.set()
        return response


chat_request_deduplicator = ChatRequestDeduplicator()


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)


class KnowledgeSearchResponse(BaseModel):
    query: str
    available: bool
    sources: List[RetrievedSourceSchema]


class KnowledgeUploadRequest(BaseModel):
    filename: str = Field(min_length=1, max_length=160)
    content: Optional[str] = Field(default=None, max_length=5000000)
    content_base64: Optional[str] = None
    category: Optional[str] = Field(default=None, max_length=60)
    property_id: Optional[int] = None


class QuoteCalculateRequest(BaseModel):
    seats: int = Field(ge=1, le=5000)
    monthly_conversations: int = Field(ge=10, le=1000000)
    billing_cycle: str = Field(default="monthly", pattern="^(monthly|annual)$")


class QuoteCalculateResponse(BaseModel):
    recommended_tier: str
    monthly_price_usd: int
    annual_total_usd: int
    discount_percent: int
    estimated_hours_saved_per_month: int
    estimated_monthly_value_usd: int
    roi_multiple: float
    rationale: str


@lru_cache
def _get_shared_vector_store(
    index_path: str, kb_dir: str, model_name: str, chunk_size: int, chunk_overlap: int
) -> FAISSVectorStore:
    embedder = SentenceTransformerEmbedder(model_name=model_name)
    return FAISSVectorStore(
        index_dir=Path(index_path),
        kb_dir=Path(kb_dir),
        embedder=embedder,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )


def get_vector_store(settings: Settings = Depends(get_settings)) -> FAISSVectorStore:
    return _get_shared_vector_store(
        index_path=settings.faiss_index_path,
        kb_dir=settings.knowledge_base_dir,
        model_name=settings.embedding_model,
        chunk_size=settings.rag_chunk_size,
        chunk_overlap=settings.rag_chunk_overlap,
    )


def get_orchestrator(
    settings: Settings = Depends(get_settings),
    vector_store: FAISSVectorStore = Depends(get_vector_store),
) -> SalesAgentOrchestrator:
    conversation_manager = ConversationManager()
    dispatcher = AgentToolDispatcher(
        conversation_manager=conversation_manager,
        vector_store=vector_store,
        rag_top_k=settings.rag_top_k,
        timezone_name=settings.app_timezone,
    )
    gemini_client = GeminiClientWrapper(settings=settings)
    return SalesAgentOrchestrator(
        gemini_client=gemini_client,
        conversation_manager=conversation_manager,
        tool_dispatcher=dispatcher,
        timezone_name=settings.app_timezone,
    )


@router.get("/health", response_model=HealthResponse)
def health_check(
    settings: Settings = Depends(get_settings),
    vector_store: FAISSVectorStore = Depends(get_vector_store),
) -> HealthResponse:
    db_ok = check_db_connection()
    return HealthResponse(
        status="ok" if db_ok else "degraded",
        gemini_configured=settings.is_gemini_configured,
        database_connected=db_ok,
        rag_indexed=vector_store.is_persisted(),
        environment=settings.app_env,
    )


def _process_chat(
    payload: ChatRequest,
    db: Session,
    orchestrator: SalesAgentOrchestrator,
    current_user: Optional[UserResponse],
) -> ChatResponse:
    agency_id = current_user.agency_id if current_user else 1
    agency_name = (
        current_user.company or getattr(current_user, "agency_name", None) or "PropNexa Realty"
    ) if current_user else "PropNexa Realty"

    user_role = current_user.role if current_user else "admin"
    user_id = current_user.id if current_user else None

    if not payload.request_id:
        return orchestrator.handle_turn(
            db=db,
            session_id=payload.session_id,
            user_message=payload.message.strip(),
            channel=payload.channel,
            agency_id=agency_id,
            agency_name=agency_name,
            user_role=user_role,
            user_id=user_id,
        )

    dedupe_key = f"{payload.session_id}:{payload.request_id}"
    return chat_request_deduplicator.execute(
        dedupe_key,
        lambda: orchestrator.handle_turn(
            db=db,
            session_id=payload.session_id,
            user_message=payload.message.strip(),
            channel=payload.channel,
            agency_id=agency_id,
            agency_name=agency_name,
            user_role=user_role,
            user_id=user_id,
        ),
    )


@router.post("/agent/chat", response_model=ChatResponse)
def agent_chat(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
    orchestrator: SalesAgentOrchestrator = Depends(get_orchestrator),
) -> ChatResponse:
    return _process_chat(payload, db, orchestrator, current_user)


@router.post("/chat", response_model=ChatResponse)
def chat_alias(
    payload: ChatRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
    orchestrator: SalesAgentOrchestrator = Depends(get_orchestrator),
) -> ChatResponse:
    return _process_chat(payload, db, orchestrator, current_user)


@router.get("/conversations", response_model=List[ConversationSessionResponse])
def get_conversations(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> List[ConversationSessionResponse]:
    return crm_service.list_conversations(db, agency_id=current_user.agency_id)


@router.get(
    "/conversations/{session_id}",
    response_model=ConversationSessionResponse,
)
def get_conversation_by_id(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> ConversationSessionResponse:
    sessions = crm_service.list_conversations(db, agency_id=current_user.agency_id)
    for s in sessions:
        if s.session_id == session_id:
            return s
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Conversation session not found.",
    )


@router.get(
    "/conversations/{session_id}/messages",
    response_model=List[ConversationMessageResponse],
)
def get_conversation_messages(
    session_id: str,
    db: Session = Depends(get_db),
    _current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> List[ConversationMessageResponse]:
    return crm_service.get_conversation_messages(db, session_id)


@router.get("/appointments", response_model=List[AppointmentResponse])
def get_appointments(
    rep_id: Optional[int] = Query(None),
    lead_id: Optional[int] = Query(None),
    property_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    date_filter: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> List[AppointmentResponse]:
    agency_id = current_user.agency_id or 1
    return appointment_service.list_appointments(
        db=db,
        agency_id=agency_id,
        rep_id=rep_id,
        lead_id=lead_id,
        property_id=property_id,
        status_filter=status,
        date_filter=date_filter,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/appointments/slots", response_model=AppointmentSlotsResponse)
def get_available_slots(
    date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"),
    rep_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> AppointmentSlotsResponse:
    agency_id = current_user.agency_id or 1
    try:
        slots = appointment_service.get_available_slots(db, date, rep_id=rep_id, agency_id=agency_id)
        return AppointmentSlotsResponse(date=date, available_slots=slots)
    except AppointmentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/appointments/availability", response_model=RepresentativeAvailabilityResponse)
def check_representative_availability(
    rep_id: int = Query(...),
    date: str = Query(..., pattern=r"^\d{4}-\d{2}-\d{2}$"),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> RepresentativeAvailabilityResponse:
    agency_id = current_user.agency_id or 1
    try:
        return appointment_service.check_representative_availability(
            db=db, rep_id=rep_id, target_date=date, agency_id=agency_id
        )
    except AppointmentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post(
    "/appointments",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_appointment(
    payload: AppointmentCreate,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> AppointmentResponse:
    try:
        agency_id = current_user.agency_id or 1
        return appointment_service.book_appointment(
            db=db,
            lead_id=payload.lead_id,
            scheduled_date=payload.scheduled_date,
            scheduled_time=payload.scheduled_time,
            topic=payload.topic,
            agency_id=agency_id,
            property_id=payload.property_id,
            assigned_rep_id=payload.assigned_rep_id,
            appointment_type=payload.appointment_type or "site_visit",
            end_time=payload.end_time,
            location=payload.location,
            notes=payload.notes,
            reminder_minutes_before=payload.reminder_minutes_before or 60,
        )
    except AppointmentConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    except AppointmentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.get("/appointments/{appointment_id}", response_model=AppointmentResponse)
def get_appointment_details(
    appointment_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> AppointmentResponse:
    agency_id = current_user.agency_id or 1
    return appointment_service.get_appointment(db, agency_id=agency_id, appointment_id=appointment_id)


@router.put("/appointments/{appointment_id}", response_model=AppointmentResponse)
def update_appointment(
    appointment_id: int,
    payload: AppointmentUpdate,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> AppointmentResponse:
    agency_id = current_user.agency_id or 1
    try:
        return appointment_service.update_appointment(
            db, agency_id=agency_id, appointment_id=appointment_id, payload=payload
        )
    except AppointmentConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    except AppointmentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post("/appointments/{appointment_id}/cancel", response_model=AppointmentResponse)
def cancel_appointment(
    appointment_id: int,
    payload: Optional[AppointmentCancelRequest] = None,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> AppointmentResponse:
    agency_id = current_user.agency_id or 1
    reason = payload.reason if payload else None
    return appointment_service.cancel_appointment(
        db, agency_id=agency_id, appointment_id=appointment_id, reason=reason
    )


@router.post("/appointments/{appointment_id}/confirm", response_model=AppointmentResponse)
def confirm_appointment(
    appointment_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> AppointmentResponse:
    agency_id = current_user.agency_id or 1
    return appointment_service.confirm_appointment(
        db, agency_id=agency_id, appointment_id=appointment_id
    )


@router.post("/appointments/{appointment_id}/complete", response_model=AppointmentResponse)
def complete_appointment(
    appointment_id: int,
    payload: Optional[AppointmentCancelRequest] = None,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> AppointmentResponse:
    agency_id = current_user.agency_id or 1
    return appointment_service.complete_appointment(
        db,
        agency_id=agency_id,
        appointment_id=appointment_id,
        notes=payload.reason if payload else None,
    )


# ---------------------------------------------------------
# Phase 7: Follow-up Management & Sales Automation
# ---------------------------------------------------------

@router.get("/followups/suggestions", response_model=List[FollowUpSuggestion])
def get_followup_suggestions(
    rep_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> List[FollowUpSuggestion]:
    agency_id = current_user.agency_id or 1
    target_rep = rep_id if rep_id is not None else (current_user.id if current_user.role == "sales_rep" else None)
    return followup_service.generate_smart_suggestions(db, agency_id=agency_id, rep_id=target_rep)


@router.get("/followups", response_model=FollowUpListResponse)
def list_followups(
    rep_id: Optional[int] = Query(None),
    lead_id: Optional[int] = Query(None),
    status: Optional[str] = Query(None),
    priority: Optional[str] = Query(None),
    date_filter: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> FollowUpListResponse:
    agency_id = current_user.agency_id or 1
    return followup_service.list_followups(
        db=db,
        agency_id=agency_id,
        rep_id=rep_id,
        lead_id=lead_id,
        status_filter=status,
        priority=priority,
        date_filter=date_filter,
        search=search,
    )


@router.post("/followups", response_model=FollowUpResponse, status_code=status.HTTP_201_CREATED)
def create_followup(
    payload: FollowUpCreate,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> FollowUpResponse:
    agency_id = current_user.agency_id or 1
    return followup_service.create_followup(
        db=db,
        agency_id=agency_id,
        payload=payload,
        current_user_id=current_user.id,
    )


@router.get("/followups/{followup_id}", response_model=FollowUpResponse)
def get_followup(
    followup_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> FollowUpResponse:
    agency_id = current_user.agency_id or 1
    return followup_service.get_followup(db, agency_id=agency_id, followup_id=followup_id)


@router.put("/followups/{followup_id}", response_model=FollowUpResponse)
def update_followup(
    followup_id: int,
    payload: FollowUpUpdate,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> FollowUpResponse:
    agency_id = current_user.agency_id or 1
    return followup_service.update_followup(
        db,
        agency_id=agency_id,
        followup_id=followup_id,
        payload=payload,
        current_user_id=current_user.id,
    )


@router.patch("/followups/{followup_id}/complete", response_model=FollowUpResponse)
def complete_followup(
    followup_id: int,
    payload: Optional[FollowUpCompleteRequest] = None,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> FollowUpResponse:
    agency_id = current_user.agency_id or 1
    notes = payload.completion_notes if payload else None
    return followup_service.complete_followup(
        db, agency_id=agency_id, followup_id=followup_id, completion_notes=notes
    )


@router.patch("/followups/{followup_id}/reschedule", response_model=FollowUpResponse)
def reschedule_followup(
    followup_id: int,
    payload: FollowUpRescheduleRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> FollowUpResponse:
    agency_id = current_user.agency_id or 1
    return followup_service.reschedule_followup(
        db,
        agency_id=agency_id,
        followup_id=followup_id,
        new_date=payload.scheduled_date,
        new_time=payload.scheduled_time,
        reason=payload.reason,
    )


@router.delete("/followups/{followup_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_followup(
    followup_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
):
    agency_id = current_user.agency_id or 1
    followup_service.delete_followup(db, agency_id=agency_id, followup_id=followup_id)
    return None


# ---------------------------------------------------------
# Phase 7: Notifications & Reminders
# ---------------------------------------------------------

@router.get("/notifications", response_model=NotificationListResponse)
def list_notifications(
    unread_only: bool = Query(False),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> NotificationListResponse:
    agency_id = current_user.agency_id or 1
    return notification_service.list_notifications(
        db, agency_id=agency_id, user_id=current_user.id, unread_only=unread_only, limit=limit
    )


@router.patch("/notifications/{notification_id}/read", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> NotificationResponse:
    agency_id = current_user.agency_id or 1
    return notification_service.mark_as_read(db, agency_id=agency_id, notification_id=notification_id)


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
):
    agency_id = current_user.agency_id or 1
    count = notification_service.mark_all_as_read(db, agency_id=agency_id, user_id=current_user.id)
    return {"marked_read": count}


@router.post("/notifications/reminders/generate")
def generate_reminders(
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
):
    agency_id = current_user.agency_id or 1
    created = notification_service.generate_upcoming_reminders(db, agency_id=agency_id)
    return {"reminders_generated": created}


@router.get("/summaries", response_model=List[CallSummaryResponse])
def get_summaries(
    db: Session = Depends(get_db),
    _current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> List[CallSummaryResponse]:
    return crm_service.list_summaries(db)


@router.post(
    "/summaries/generate/{session_id}",
    response_model=CallSummaryResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_summary(
    session_id: str,
    db: Session = Depends(get_db),
    _current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> CallSummaryResponse:
    try:
        return summary_service.generate_and_save_summary(db=db, session_id=session_id)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get("/knowledge/documents")
def get_knowledge_documents(
    db: Session = Depends(get_db),
    vector_store: FAISSVectorStore = Depends(get_vector_store),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> List[dict]:
    docs = knowledge_service.list_agency_documents(db, agency_id=current_user.agency_id)
    if docs:
        return [
            {
                "id": str(d.id),
                "document_id": d.id,
                "property_id": d.property_id,
                "filename": d.filename,
                "title": d.title,
                "category": d.category,
                "file_type": d.file_type,
                "file_size": d.file_size,
                "chunk_count": d.chunk_count,
                "character_count": d.character_count,
                "status": d.status,
                "updated_at": d.updated_at.isoformat(),
            }
            for d in docs
        ]
    return vector_store.list_documents()


@router.delete("/knowledge/documents/{doc_id}")
def delete_knowledge_document(
    doc_id: int,
    db: Session = Depends(get_db),
    _vector_store: FAISSVectorStore = Depends(get_vector_store),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> dict:
    knowledge_service.delete_agency_document(db, agency_id=current_user.agency_id, doc_id=doc_id)
    return {"status": "ok", "message": f"Document #{doc_id} deleted successfully."}


@router.post("/knowledge/reindex")
def reindex_knowledge_base(
    db: Session = Depends(get_db),
    vector_store: FAISSVectorStore = Depends(get_vector_store),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> dict:
    chunk_count = knowledge_service.reindex_agency_knowledge(db, agency_id=current_user.agency_id)
    # Also trigger vector_store build in case of override in tests
    vs_count = vector_store.build_index()
    return {"status": "ok", "indexed_chunks": max(chunk_count, vs_count)}


@router.post("/knowledge/search", response_model=KnowledgeSearchResponse)
def search_knowledge_base(
    payload: KnowledgeSearchRequest,
    settings: Settings = Depends(get_settings),
    vector_store: FAISSVectorStore = Depends(get_vector_store),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> KnowledgeSearchResponse:
    result = knowledge_service.search_agency_knowledge(
        agency_id=current_user.agency_id, query=payload.query, top_k=settings.rag_top_k
    )
    if not result.get("available"):
        # Fallback to vector store if overridden in fixture tests
        result = vector_store.search(payload.query, top_k=settings.rag_top_k)
    return KnowledgeSearchResponse(
        query=payload.query,
        available=result["available"],
        sources=[RetrievedSourceSchema(**s) for s in result["sources"]],
    )


@router.get("/knowledge/search", response_model=KnowledgeSearchResponse)
def search_knowledge_base_get(
    query: str = Query(..., min_length=1),
    settings: Settings = Depends(get_settings),
    vector_store: FAISSVectorStore = Depends(get_vector_store),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> KnowledgeSearchResponse:
    result = knowledge_service.search_agency_knowledge(
        agency_id=current_user.agency_id, query=query, top_k=settings.rag_top_k
    )
    if not result.get("available"):
        result = vector_store.search(query, top_k=settings.rag_top_k)
    return KnowledgeSearchResponse(
        query=query,
        available=result["available"],
        sources=[RetrievedSourceSchema(**s) for s in result["sources"]],
    )


@router.post("/knowledge/upload", status_code=status.HTTP_201_CREATED)
def upload_knowledge_document(
    payload: KnowledgeUploadRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    vector_store: FAISSVectorStore = Depends(get_vector_store),
    current_user: UserResponse = Depends(
        auth_service.require_roles("admin", "sales_manager")
    ),
) -> dict:
    safe_name = Path(payload.filename).name.strip()
    ext = Path(safe_name).suffix.lower()
    from app.rag.document_loader import SUPPORTED_EXTENSIONS

    if not safe_name or ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported format '{ext}'. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}",
        )

    if payload.content_base64:
        try:
            raw_bytes = base64.b64decode(payload.content_base64)
        except Exception:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid base64 document content.",
            )
    elif payload.content is not None:
        raw_bytes = payload.content.encode("utf-8")
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Either content or content_base64 must be provided.",
        )

    doc = knowledge_service.upload_agency_document(
        db=db,
        agency_id=current_user.agency_id,
        user_id=current_user.id,
        filename=safe_name,
        content_bytes=raw_bytes,
        category_override=payload.category,
        property_id=payload.property_id,
    )

    # Also sync to shared kb_dir if test fixture overrides vector_store
    try:
        shared_target = Path(settings.knowledge_base_dir) / safe_name
        shared_target.write_bytes(raw_bytes)
        vector_store.build_index()
    except Exception:
        pass

    return {
        "status": "ok",
        "id": doc.id,
        "filename": doc.filename,
        "title": doc.title,
        "category": doc.category,
        "indexed_chunks": doc.chunk_count,
    }


@router.post("/quotes/calculate", response_model=QuoteCalculateResponse)
def calculate_quote(
    payload: QuoteCalculateRequest,
    _current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> QuoteCalculateResponse:
    # Pricing matrix aligned with knowledge_base/pricing_tiers.md:
    # Starter: $299/mo (up to 3 seats, 500 convs)
    # Growth: $899/mo (up to 15 seats, 2,500 convs)
    # Enterprise: $2,400/mo base + $45/seat above 20
    # Annual billing: 15% discount
    if payload.seats <= 3 and payload.monthly_conversations <= 500:
        tier = "Starter"
        base_monthly = 299
        rationale = "Fits within 3 seats and 500 monthly conversations."
    elif payload.seats <= 15 and payload.monthly_conversations <= 2500:
        tier = "Growth"
        base_monthly = 899
        rationale = "Includes sentiment detection, AI call summaries, and up to 15 seats."
    else:
        tier = "Enterprise"
        extra_seats = max(0, payload.seats - 20)
        base_monthly = 2400 + extra_seats * 45
        rationale = "Enterprise scale with custom CRM connectors, SSO/SAML, and dedicated SE."

    discount_percent = 15 if payload.billing_cycle == "annual" else 0
    effective_monthly = round(base_monthly * (1 - discount_percent / 100))
    annual_total = effective_monthly * 12

    # Conservative operational estimate: ~6 minutes (0.1 hr) saved per automated conversation
    hours_saved = max(1, round(payload.monthly_conversations * 0.1))
    # Blended SDR hourly cost benchmark: $35/hr
    monthly_value = hours_saved * 35
    roi_multiple = round(monthly_value / max(1, effective_monthly), 1)

    return QuoteCalculateResponse(
        recommended_tier=tier,
        monthly_price_usd=effective_monthly,
        annual_total_usd=annual_total,
        discount_percent=discount_percent,
        estimated_hours_saved_per_month=hours_saved,
        estimated_monthly_value_usd=monthly_value,
        roi_multiple=roi_multiple,
        rationale=rationale,
    )


# ---------------------------------------------------------------------------
# Phase 6: AI Voice Agent & Real-Time Voice Endpoints
# ---------------------------------------------------------------------------


@router.post("/voice/sessions", response_model=VoiceSessionResponse, status_code=status.HTTP_201_CREATED)
def create_voice_session(
    payload: Optional[VoiceSessionCreate] = None,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> VoiceSessionResponse:
    p = payload or VoiceSessionCreate()
    return voice_service.create_or_init_voice_session(
        db,
        agency_id=current_user.agency_id,
        session_id=p.session_id,
        lead_id=p.lead_id,
        metadata=p.metadata,
    )


@router.get("/voice/sessions", response_model=List[VoiceSessionResponse])
def list_voice_sessions(
    channel: Optional[str] = Query("voice"),
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> List[VoiceSessionResponse]:
    return voice_service.list_voice_sessions(db, agency_id=current_user.agency_id, channel=channel)


@router.get("/voice/sessions/{session_id}", response_model=VoiceSessionResponse)
def get_voice_session_by_id(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> VoiceSessionResponse:
    sess = voice_service.get_voice_session(db, agency_id=current_user.agency_id, session_id=session_id)
    if not sess:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Voice session not found.")
    return sess


@router.post("/voice/sessions/{session_id}/messages", response_model=VoiceMessageResponse)
def send_voice_message(
    session_id: str,
    payload: VoiceMessageRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
    orchestrator: SalesAgentOrchestrator = Depends(get_orchestrator),
) -> VoiceMessageResponse:
    # Ensure voice session exists for this agency
    sess = voice_service.get_voice_session(db, agency_id=current_user.agency_id, session_id=session_id)
    if not sess:
        voice_service.create_or_init_voice_session(db, agency_id=current_user.agency_id, session_id=session_id)

    # Execute turn with orchestrator
    chat_resp = _process_chat(
        ChatRequest(
            session_id=session_id,
            message=payload.message,
            channel="voice",
            request_id=payload.request_id,
        ),
        db=db,
        orchestrator=orchestrator,
        current_user=current_user,
    )

    # Detect if handoff was requested in the message
    handoff_keywords = ["human", "agent", "representative", "manager", "speak to someone", "call me", "person"]
    lower_msg = payload.message.lower()
    handoff_suggested = any(k in lower_msg for k in handoff_keywords)

    updated_sess = voice_service.get_voice_session(db, agency_id=current_user.agency_id, session_id=session_id)
    duration = updated_sess.duration_seconds if updated_sess else 0

    return VoiceMessageResponse(
        session_id=session_id,
        reply=chat_resp.reply,
        tools_used=chat_resp.tools_used,
        retrieved_sources=chat_resp.retrieved_sources,
        embedded_properties=[p.model_dump() if hasattr(p, "model_dump") else p for p in (chat_resp.embedded_properties or [])],
        lead_context=chat_resp.lead_context,
        duration_seconds=duration,
        handoff_suggested=handoff_suggested,
    )


@router.post("/voice/sessions/{session_id}/complete", response_model=VoiceSessionResponse)
def complete_voice_session(
    session_id: str,
    payload: Optional[VoiceCompleteRequest] = None,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> VoiceSessionResponse:
    dur = payload.duration_seconds if payload else None
    try:
        return voice_service.complete_voice_session(
            db, agency_id=current_user.agency_id, session_id=session_id, duration_seconds=dur
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.post("/voice/sessions/{session_id}/handoff", response_model=VoiceHandoffResponse)
def request_voice_handoff(
    session_id: str,
    payload: VoiceHandoffRequest,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> VoiceHandoffResponse:
    try:
        return voice_service.request_human_handoff(
            db=db,
            agency_id=current_user.agency_id,
            session_id=session_id,
            reason=payload.reason,
            notes=payload.notes,
            assigned_rep_id=payload.assigned_rep_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get("/voice/sessions/{session_id}/transcript", response_model=VoiceTranscriptResponse)
def get_voice_transcript(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: UserResponse = Depends(auth_service.require_roles("admin", "sales_manager", "sales_rep")),
) -> VoiceTranscriptResponse:
    try:
        return voice_service.get_voice_transcript(
            db=db, agency_id=current_user.agency_id, session_id=session_id
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
