from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Property(Base):
    """Agency-scoped real estate property inventory listing."""

    __tablename__ = "properties"
    __table_args__ = (
        Index("ix_properties_agency_city_type", "agency_id", "city", "property_type"),
        Index("ix_properties_agency_status_price", "agency_id", "property_status", "price"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    agency_id: Mapped[int] = mapped_column(
        ForeignKey("agencies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    property_title: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    project_name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    developer_name: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    property_type: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    listing_purpose: Mapped[str] = mapped_column(String(20), default="buy", nullable=False, index=True)
    property_category: Mapped[str] = mapped_column(String(40), default="residential", nullable=False, index=True)
    bhk: Mapped[Optional[str]] = mapped_column("BHK", String(24), nullable=True, index=True)
    bathrooms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    built_up_area: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    carpet_area: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    price: Mapped[float] = mapped_column(Numeric(14, 2), nullable=False, index=True)
    price_per_sqft: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    city: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    locality: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    full_address: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    amenities: Mapped[str] = mapped_column(Text, default="[]", nullable=False)
    furnishing_status: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    parking: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    floor_number: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    total_floors: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    possession_status: Mapped[str] = mapped_column(
        String(60), default="Ready to Move", nullable=False, index=True
    )
    possession_date: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    rera_number: Mapped[Optional[str]] = mapped_column("RERA_number", String(120), nullable=True)
    property_status: Mapped[str] = mapped_column(
        String(40), default="Available", nullable=False, index=True
    )
    approval_status: Mapped[str] = mapped_column(
        String(32), default="approved", nullable=False, index=True
    )
    is_published: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)
    submission_source: Mapped[str] = mapped_column(String(32), default="admin", nullable=False)
    submitted_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    owner_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    owner_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    owner_phone: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    featured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    agency: Mapped["Agency"] = relationship(back_populates="properties")
    images: Mapped[list["PropertyImage"]] = relationship(
        back_populates="property",
        cascade="all, delete-orphan",
        order_by="PropertyImage.sort_order, PropertyImage.id",
    )
    media_assets: Mapped[list["PropertyMedia"]] = relationship(
        back_populates="property",
        cascade="all, delete-orphan",
        order_by="PropertyMedia.id",
    )


class PropertyImage(Base):
    """Image asset reference linked to a property listing."""

    __tablename__ = "property_images"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    property_id: Mapped[int] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agency_id: Mapped[int] = mapped_column(
        ForeignKey("agencies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    image_url: Mapped[str] = mapped_column(String(500), nullable=False)
    caption: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mime_type: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    file_size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    property: Mapped["Property"] = relationship(back_populates="images")


class PropertyMedia(Base):
    """Videos, floor plans, brochures, and legal documents attached to a property."""

    __tablename__ = "property_media"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    property_id: Mapped[int] = mapped_column(
        ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True
    )
    agency_id: Mapped[int] = mapped_column(
        ForeignKey("agencies.id", ondelete="CASCADE"), nullable=False, index=True
    )
    media_type: Mapped[str] = mapped_column(String(32), nullable=False)  # video, floor_plan, brochure, document
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    file_url: Mapped[str] = mapped_column(String(500), nullable=False)
    mime_type: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    file_size_bytes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, nullable=False
    )

    property: Mapped["Property"] = relationship(back_populates="media_assets")
