from datetime import datetime, timezone
from typing import TYPE_CHECKING, List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base

if TYPE_CHECKING:
    from app.models.agency import Agency
    from app.models.entities import Appointment, CallSummary, ConversationSession
    from app.models.user import User


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Lead(Base):
    """Real estate buyer lead linked to an agency and sales representative."""

    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    agency_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("agencies.id", ondelete="CASCADE"), nullable=False, index=True, default=1
    )

    # Core contact details
    full_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)  # Backward compat
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    phone_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)  # Backward compat
    whatsapp_number: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)

    # Real Estate Buyer Requirements
    budget_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    budget_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    budget: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)  # Textual budget (e.g. "₹1.5 - 2.0 Cr")
    preferred_city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True, index=True)
    preferred_locality: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    preferred_property_type: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)  # Apartment, Villa, Plot, Commercial, Penthouse
    preferred_bhk: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)  # 1 BHK, 2 BHK, 3 BHK, 4+ BHK
    preferred_area_min: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # Sq Ft
    preferred_area_max: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # Sq Ft
    purpose: Mapped[str] = mapped_column(String(32), default="buy", nullable=False)  # buy, invest

    # CRM Pipeline & Sales Attributes
    lead_source: Mapped[str] = mapped_column(
        String(50), default="website", nullable=False
    )  # website, referral, social_media, advertisement, walk_in, call, manual_entry
    lead_status: Mapped[str] = mapped_column(
        String(40), default="new", nullable=False, index=True
    )  # new, contacted, qualified, site_visit, negotiation, converted, lost
    lead_temperature: Mapped[str] = mapped_column(
        String(20), default="warm", nullable=False, index=True
    )  # hot, warm, cold
    assigned_rep_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    buyer_user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    interested_property_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("properties.id", ondelete="SET NULL"), nullable=True, index=True
    )
    enquiry_type: Mapped[str] = mapped_column(String(32), default="general", nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Legacy & AI evaluation fields (preserved for existing conversational tests)
    company: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    company_size: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    product_interest: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    requirements: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    timeline: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    lead_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    lead_category: Mapped[str] = mapped_column(String(24), default="UNQUALIFIED", nullable=False)
    sentiment: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)
    urgency: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    objections_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    deal_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    converted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Phase 9: Buyer Communication Consent & Opt-Out Preferences
    whatsapp_opt_in: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_opt_in: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    opted_out: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    opted_out_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    last_inbound_whatsapp_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    @property
    def objections_list(self) -> List[str]:
        import json

        if not self.objections_json:
            return []
        try:
            parsed = json.loads(self.objections_json)
            return [str(x) for x in parsed] if isinstance(parsed, list) else []
        except Exception:
            return []

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    # Relationships
    agency: Mapped[Optional["Agency"]] = relationship("Agency", back_populates="leads")
    assigned_rep: Mapped[Optional["User"]] = relationship(
        "User", foreign_keys=[assigned_rep_id], back_populates="assigned_leads"
    )
    activities: Mapped[List["LeadActivity"]] = relationship(
        "LeadActivity",
        back_populates="lead",
        cascade="all, delete-orphan",
        order_by="LeadActivity.created_at.desc()",
    )
    score_history: Mapped[List["LeadScoreHistory"]] = relationship(
        "LeadScoreHistory",
        back_populates="lead",
        cascade="all, delete-orphan",
        order_by="LeadScoreHistory.created_at.desc()",
    )
    sessions: Mapped[List["ConversationSession"]] = relationship(
        "ConversationSession", back_populates="lead", cascade="all, delete-orphan"
    )
    appointments: Mapped[List["Appointment"]] = relationship(
        "Appointment", back_populates="lead", cascade="all, delete-orphan"
    )
    followups: Mapped[List["FollowUp"]] = relationship(
        "FollowUp", back_populates="lead", cascade="all, delete-orphan"
    )
    summaries: Mapped[List["CallSummary"]] = relationship(
        "CallSummary", back_populates="lead", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_leads_agency_status", "agency_id", "lead_status"),
        Index("ix_leads_agency_temp", "agency_id", "lead_temperature"),
        Index("ix_leads_agency_city", "agency_id", "preferred_city"),
        Index("ix_leads_agency_created", "agency_id", "created_at"),
    )


class LeadActivity(Base):
    """Audit and timeline event for a real estate lead."""

    __tablename__ = "lead_activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    agency_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("agencies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lead_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    activity_type: Mapped[str] = mapped_column(
        String(50), nullable=False
    )  # lead_created, status_changed, temperature_changed, rep_assigned, note_added, lead_updated, site_visit_scheduled
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    details_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    lead: Mapped["Lead"] = relationship("Lead", back_populates="activities")
    user: Mapped[Optional["User"]] = relationship("User")

    __table_args__ = (
        Index("ix_lead_activities_lead_type", "lead_id", "activity_type"),
    )


class LeadScoreHistory(Base):
    """Persistent score snapshot tracking lead intelligence progression over time."""

    __tablename__ = "lead_score_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    agency_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("agencies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    lead_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("leads.id", ondelete="CASCADE"), nullable=False, index=True
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    previous_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    category: Mapped[str] = mapped_column(String(24), nullable=False)
    conversion_probability: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    prediction_method: Mapped[str] = mapped_column(String(40), default="rule_based_estimate", nullable=False)
    positive_factors_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    negative_factors_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    missing_info_json: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    trigger_event: Mapped[str] = mapped_column(String(80), default="recalculation", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    lead: Mapped["Lead"] = relationship("Lead", back_populates="score_history")
