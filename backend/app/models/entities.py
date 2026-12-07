from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base
from app.models.lead import Lead, LeadActivity


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ConversationSession(Base):
    """Conversation session tracking channel, linked lead, and structured customer memory."""

    __tablename__ = "conversation_sessions"

    session_id: Mapped[str] = mapped_column(String(80), primary_key=True, index=True)
    agency_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    lead_id: Mapped[Optional[int]] = mapped_column(ForeignKey("leads.id"), nullable=True)
    channel: Mapped[str] = mapped_column(String(20), default="text", nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="in_progress", nullable=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    handoff_status: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    handoff_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    assigned_rep_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sentiment: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    memory_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    last_message_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    lead: Mapped[Optional["Lead"]] = relationship(back_populates="sessions")
    messages: Mapped[list["ConversationMessage"]] = relationship(
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="ConversationMessage.id",
    )
    summaries: Mapped[list["CallSummary"]] = relationship(back_populates="session")
    handoff_requests: Mapped[list["HandoffRequest"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class ConversationMessage(Base):
    """Individual turn in a sales conversation session."""

    __tablename__ = "conversation_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("conversation_sessions.session_id"), nullable=False, index=True
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    speaker_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    tools_used_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    retrieved_sources_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    embedded_properties_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    session: Mapped["ConversationSession"] = relationship(back_populates="messages")


class Appointment(Base):
    """Scheduled product demo, site visit or sales consultation linked to a lead."""

    __tablename__ = "appointments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    agency_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("agencies.id", ondelete="CASCADE"), nullable=False, index=True, default=1
    )
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    property_id: Mapped[Optional[int]] = mapped_column(ForeignKey("properties.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_rep_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    buyer_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    appointment_type: Mapped[str] = mapped_column(String(50), default="site_visit", nullable=False)
    scheduled_date: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    scheduled_time: Mapped[str] = mapped_column(String(20), nullable=False)
    end_time: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    topic: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="scheduled", nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reminder_minutes_before: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    lead: Mapped["Lead"] = relationship(back_populates="appointments")
    property: Mapped[Optional["Property"]] = relationship("Property")
    assigned_rep: Mapped[Optional["User"]] = relationship(
        "User", foreign_keys=[assigned_rep_id]
    )


class FollowUp(Base):
    """Persistent sales follow-up task assigned to a sales representative."""

    __tablename__ = "follow_ups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    agency_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("agencies.id", ondelete="CASCADE"), nullable=False, index=True, default=1
    )
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_rep_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    followup_type: Mapped[str] = mapped_column(String(50), default="call", nullable=False)
    scheduled_date: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    scheduled_time: Mapped[str] = mapped_column(String(20), default="10:00", nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False, index=True)
    reminder_minutes_before: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    completion_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    lead: Mapped["Lead"] = relationship("Lead", back_populates="followups")
    assigned_rep: Mapped[Optional["User"]] = relationship("User")


class Notification(Base):
    """In-app alert and notification for sales reps and agency staff."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    agency_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("agencies.id", ondelete="CASCADE"), nullable=False, index=True, default=1
    )
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(50), default="general", nullable=False)
    priority: Mapped[str] = mapped_column(String(20), default="medium", nullable=False)
    link_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped[Optional["User"]] = relationship("User")


class CallSummary(Base):
    """Persisted structured call summary generated after sales conversations."""

    __tablename__ = "call_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    agency_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("conversation_sessions.session_id"), nullable=False, index=True
    )
    lead_id: Mapped[Optional[int]] = mapped_column(ForeignKey("leads.id"), nullable=True)
    customer_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    company: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    requirements: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    product_interest: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    budget: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    sentiment: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    lead_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    lead_category: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    objections_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    properties_discussed_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    questions_raised_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    next_action: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    appointment_status: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    session: Mapped["ConversationSession"] = relationship(back_populates="summaries")
    lead: Mapped[Optional["Lead"]] = relationship(back_populates="summaries")


class HandoffRequest(Base):
    """Human sales representative transfer request from AI voice/chat session."""

    __tablename__ = "handoff_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    agency_id: Mapped[int] = mapped_column(ForeignKey("agencies.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("conversation_sessions.session_id", ondelete="CASCADE"), nullable=False, index=True
    )
    lead_id: Mapped[Optional[int]] = mapped_column(ForeignKey("leads.id", ondelete="SET NULL"), nullable=True, index=True)
    requested_by: Mapped[str] = mapped_column(String(50), default="buyer", nullable=False)
    reason: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="pending", nullable=False, index=True)
    assigned_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    session: Mapped["ConversationSession"] = relationship(back_populates="handoff_requests")
    lead: Mapped[Optional["Lead"]] = relationship("Lead")
