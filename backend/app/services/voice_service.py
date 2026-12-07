import json
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.entities import (
    CallSummary,
    ConversationMessage,
    ConversationSession,
    HandoffRequest,
    Lead,
    LeadActivity,
)
from app.models.user import User
from app.schemas.voice import (
    TranscriptMessageResponse,
    VoiceHandoffResponse,
    VoiceSessionResponse,
    VoiceTranscriptResponse,
)
from app.services import summary_service


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _safe_json_list(raw: Optional[str]) -> List[Any]:
    if not raw:
        return []
    try:
        val = json.loads(raw)
        return val if isinstance(val, list) else []
    except Exception:
        return []


def create_or_init_voice_session(
    db: Session,
    agency_id: int,
    session_id: Optional[str] = None,
    lead_id: Optional[int] = None,
    metadata: Optional[Dict[str, Any]] = None,
) -> VoiceSessionResponse:
    now = _utcnow()
    sess_id = session_id or f"voice_{int(now.timestamp())}_{agency_id}"

    session = (
        db.query(ConversationSession)
        .filter(ConversationSession.session_id == sess_id)
        .first()
    )

    if session:
        session.channel = "voice"
        if not session.agency_id:
            session.agency_id = agency_id
        if lead_id and not session.lead_id:
            session.lead_id = lead_id
        if metadata:
            curr_meta = _safe_json_list(session.metadata_json) if isinstance(_safe_json_list(session.metadata_json), dict) else {}
            try:
                curr_meta = json.loads(session.metadata_json or "{}")
            except Exception:
                curr_meta = {}
            curr_meta.update(metadata)
            session.metadata_json = json.dumps(curr_meta)
        session.last_message_at = now
        db.commit()
        db.refresh(session)
    else:
        session = ConversationSession(
            session_id=sess_id,
            agency_id=agency_id,
            lead_id=lead_id,
            channel="voice",
            status="in_progress",
            duration_seconds=0,
            metadata_json=json.dumps(metadata or {}),
            started_at=now,
            last_message_at=now,
        )
        db.add(session)
        db.commit()
        db.refresh(session)

    lead_name = None
    if session.lead:
        lead_name = session.lead.full_name or session.lead.name

    assigned_rep_name = None
    if session.assigned_rep_id:
        rep = db.query(User).filter(User.id == session.assigned_rep_id).first()
        if rep:
            assigned_rep_name = rep.name

    return VoiceSessionResponse(
        session_id=session.session_id,
        agency_id=session.agency_id or agency_id,
        lead_id=session.lead_id,
        lead_name=lead_name,
        channel=session.channel,
        status=session.status or "in_progress",
        duration_seconds=session.duration_seconds or 0,
        handoff_status=session.handoff_status,
        handoff_reason=session.handoff_reason,
        assigned_rep_id=session.assigned_rep_id,
        assigned_rep_name=assigned_rep_name,
        started_at=session.started_at,
        last_message_at=session.last_message_at,
        message_count=len(session.messages),
    )


def list_voice_sessions(
    db: Session, agency_id: int, channel: Optional[str] = "voice"
) -> List[VoiceSessionResponse]:
    query = db.query(ConversationSession).filter(ConversationSession.agency_id == agency_id)
    if channel:
        query = query.filter(ConversationSession.channel == channel)
    rows = query.order_by(ConversationSession.last_message_at.desc()).all()

    results: List[VoiceSessionResponse] = []
    for s in rows:
        lead_name = None
        if s.lead:
            lead_name = s.lead.full_name or s.lead.name

        assigned_rep_name = None
        if s.assigned_rep_id:
            rep = db.query(User).filter(User.id == s.assigned_rep_id).first()
            if rep:
                assigned_rep_name = rep.name

        results.append(
            VoiceSessionResponse(
                session_id=s.session_id,
                agency_id=s.agency_id or agency_id,
                lead_id=s.lead_id,
                lead_name=lead_name,
                channel=s.channel,
                status=s.status or "in_progress",
                duration_seconds=s.duration_seconds or 0,
                handoff_status=s.handoff_status,
                handoff_reason=s.handoff_reason,
                assigned_rep_id=s.assigned_rep_id,
                assigned_rep_name=assigned_rep_name,
                started_at=s.started_at,
                last_message_at=s.last_message_at,
                message_count=len(s.messages),
            )
        )
    return results


def get_voice_session(
    db: Session, agency_id: int, session_id: str
) -> Optional[VoiceSessionResponse]:
    s = (
        db.query(ConversationSession)
        .filter(
            ConversationSession.session_id == session_id,
            ConversationSession.agency_id == agency_id,
        )
        .first()
    )
    if not s:
        return None

    lead_name = None
    if s.lead:
        lead_name = s.lead.full_name or s.lead.name

    assigned_rep_name = None
    if s.assigned_rep_id:
        rep = db.query(User).filter(User.id == s.assigned_rep_id).first()
        if rep:
            assigned_rep_name = rep.name

    return VoiceSessionResponse(
        session_id=s.session_id,
        agency_id=s.agency_id or agency_id,
        lead_id=s.lead_id,
        lead_name=lead_name,
        channel=s.channel,
        status=s.status or "in_progress",
        duration_seconds=s.duration_seconds or 0,
        handoff_status=s.handoff_status,
        handoff_reason=s.handoff_reason,
        assigned_rep_id=s.assigned_rep_id,
        assigned_rep_name=assigned_rep_name,
        started_at=s.started_at,
        last_message_at=s.last_message_at,
        message_count=len(s.messages),
    )


def complete_voice_session(
    db: Session, agency_id: int, session_id: str, duration_seconds: Optional[int] = None
) -> VoiceSessionResponse:
    s = (
        db.query(ConversationSession)
        .filter(
            ConversationSession.session_id == session_id,
            ConversationSession.agency_id == agency_id,
        )
        .first()
    )
    if not s:
        raise ValueError(f"Voice session '{session_id}' not found for agency {agency_id}.")

    now = _utcnow()
    s.status = "completed"
    if duration_seconds is not None:
        s.duration_seconds = max(0, duration_seconds)
    elif s.started_at:
        calc_dur = int((now - s.started_at).total_seconds())
        s.duration_seconds = max(0, calc_dur)

    s.last_message_at = now
    db.commit()
    db.refresh(s)

    # Automatically generate structured call summary
    try:
        summary_service.generate_and_save_summary(db=db, session_id=session_id)
    except Exception:
        # Non-critical if memory was minimal
        pass

    lead_name = None
    if s.lead:
        lead_name = s.lead.full_name or s.lead.name

    assigned_rep_name = None
    if s.assigned_rep_id:
        rep = db.query(User).filter(User.id == s.assigned_rep_id).first()
        if rep:
            assigned_rep_name = rep.name

    return VoiceSessionResponse(
        session_id=s.session_id,
        agency_id=s.agency_id or agency_id,
        lead_id=s.lead_id,
        lead_name=lead_name,
        channel=s.channel,
        status=s.status,
        duration_seconds=s.duration_seconds,
        handoff_status=s.handoff_status,
        handoff_reason=s.handoff_reason,
        assigned_rep_id=s.assigned_rep_id,
        assigned_rep_name=assigned_rep_name,
        started_at=s.started_at,
        last_message_at=s.last_message_at,
        message_count=len(s.messages),
    )


def request_human_handoff(
    db: Session,
    agency_id: int,
    session_id: str,
    reason: str,
    notes: Optional[str] = None,
    assigned_rep_id: Optional[int] = None,
) -> VoiceHandoffResponse:
    session = (
        db.query(ConversationSession)
        .filter(
            ConversationSession.session_id == session_id,
            ConversationSession.agency_id == agency_id,
        )
        .first()
    )
    if not session:
        raise ValueError(f"Voice session '{session_id}' not found for agency {agency_id}.")

    now = _utcnow()

    # Find representative if assigned or available in agency
    assigned_rep = None
    if assigned_rep_id:
        assigned_rep = (
            db.query(User)
            .filter(User.id == assigned_rep_id, User.agency_id == agency_id)
            .first()
        )
    if not assigned_rep:
        # Auto-match available representative in agency
        assigned_rep = (
            db.query(User)
            .filter(
                User.agency_id == agency_id,
                User.role.in_(["sales_rep", "sales_manager"]),
            )
            .first()
        )

    status = "assigned" if assigned_rep else "pending"

    # Create HandoffRequest entry
    handoff = HandoffRequest(
        agency_id=agency_id,
        session_id=session_id,
        lead_id=session.lead_id,
        requested_by="buyer",
        reason=reason.strip(),
        status=status,
        assigned_user_id=assigned_rep.id if assigned_rep else None,
        notes=notes.strip() if notes else None,
        created_at=now,
    )
    db.add(handoff)

    # Update session status
    session.status = "handed_off"
    session.handoff_status = status
    session.handoff_reason = reason.strip()
    if assigned_rep:
        session.assigned_rep_id = assigned_rep.id
    session.last_message_at = now

    # Also log timeline activity on lead if linked
    if session.lead_id:
        act = LeadActivity(
            agency_id=agency_id,
            lead_id=session.lead_id,
            user_id=assigned_rep.id if assigned_rep else None,
            activity_type="rep_assigned" if assigned_rep else "status_changed",
            title=f"Live Voice Handoff: {reason.strip()}",
            description=(
                f"Conversation session '{session_id}' transferred to "
                f"{assigned_rep.name if assigned_rep else 'Agency Queue (Pending)'}. "
                f"Reason: {reason.strip()}."
            ),
            created_at=now,
        )
        db.add(act)

    db.commit()
    db.refresh(handoff)

    msg = (
        f"Transferred to {assigned_rep.name}."
        if assigned_rep
        else "Handoff request logged. A sales representative will join shortly."
    )

    return VoiceHandoffResponse(
        handoff_id=handoff.id,
        session_id=session_id,
        agency_id=agency_id,
        lead_id=session.lead_id,
        status=status,
        reason=handoff.reason,
        assigned_rep_id=assigned_rep.id if assigned_rep else None,
        assigned_rep_name=assigned_rep.name if assigned_rep else None,
        notes=handoff.notes,
        created_at=handoff.created_at,
        message=msg,
    )


def get_voice_transcript(
    db: Session, agency_id: int, session_id: str
) -> VoiceTranscriptResponse:
    s = (
        db.query(ConversationSession)
        .filter(
            ConversationSession.session_id == session_id,
            ConversationSession.agency_id == agency_id,
        )
        .first()
    )
    if not s:
        raise ValueError(f"Voice session '{session_id}' not found for agency {agency_id}.")

    messages: List[TranscriptMessageResponse] = []
    for m in s.messages:
        tools = _safe_json_list(m.tools_used_json)
        props = _safe_json_list(getattr(m, "embedded_properties_json", None))
        messages.append(
            TranscriptMessageResponse(
                id=m.id,
                session_id=m.session_id,
                role=m.role,
                speaker_name=m.speaker_name,
                content=m.content,
                tools_used=tools,
                embedded_properties=props,
                created_at=m.created_at,
            )
        )

    # Check for summary
    summary_dict = None
    if s.summaries:
        latest = sorted(s.summaries, key=lambda x: x.created_at, reverse=True)[0]
        summary_dict = {
            "id": latest.id,
            "customer_name": latest.customer_name,
            "requirements": latest.requirements,
            "budget": latest.budget,
            "lead_score": latest.lead_score,
            "lead_category": latest.lead_category,
            "properties_discussed": _safe_json_list(getattr(latest, "properties_discussed_json", None)),
            "questions_raised": _safe_json_list(getattr(latest, "questions_raised_json", None)),
            "next_action": latest.next_action,
        }

    return VoiceTranscriptResponse(
        session_id=s.session_id,
        agency_id=s.agency_id or agency_id,
        status=s.status or "in_progress",
        duration_seconds=s.duration_seconds or 0,
        messages=messages,
        summary=summary_dict,
    )
