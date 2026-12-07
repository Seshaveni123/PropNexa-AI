"""Public Marketplace, Owner Submissions, Buyer Portal & Single-Agency Support.

Revision ID: 0008_public_marketplace_and_buyer_portal
Revises: 0007_phase9_integrations_and_communications
Create Date: 2026-12-01 20:15:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0008_public_marketplace_and_buyer_portal"
down_revision: Union[str, None] = "0007_phase9_integrations_and_communications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    # 1. Properties columns for public marketplace, rentals, approvals, owner submissions
    if "properties" in existing_tables:
        existing_cols = {col["name"] for col in inspector.get_columns("properties")}
        with op.batch_alter_table("properties") as batch_op:
            if "listing_purpose" not in existing_cols:
                batch_op.add_column(sa.Column("listing_purpose", sa.String(length=20), nullable=False, server_default="buy"))
            if "property_category" not in existing_cols:
                batch_op.add_column(sa.Column("property_category", sa.String(length=40), nullable=False, server_default="residential"))
            if "bathrooms" not in existing_cols:
                batch_op.add_column(sa.Column("bathrooms", sa.Integer(), nullable=True))
            if "parking" not in existing_cols:
                batch_op.add_column(sa.Column("parking", sa.String(length=60), nullable=True))
            if "floor_number" not in existing_cols:
                batch_op.add_column(sa.Column("floor_number", sa.Integer(), nullable=True))
            if "total_floors" not in existing_cols:
                batch_op.add_column(sa.Column("total_floors", sa.Integer(), nullable=True))
            if "approval_status" not in existing_cols:
                batch_op.add_column(sa.Column("approval_status", sa.String(length=32), nullable=False, server_default="approved"))
            if "is_published" not in existing_cols:
                batch_op.add_column(sa.Column("is_published", sa.Boolean(), nullable=False, server_default="1"))
            if "submission_source" not in existing_cols:
                batch_op.add_column(sa.Column("submission_source", sa.String(length=32), nullable=False, server_default="admin"))
            if "submitted_by_user_id" not in existing_cols:
                batch_op.add_column(sa.Column("submitted_by_user_id", sa.Integer(), nullable=True))
            if "owner_name" not in existing_cols:
                batch_op.add_column(sa.Column("owner_name", sa.String(length=120), nullable=True))
            if "owner_email" not in existing_cols:
                batch_op.add_column(sa.Column("owner_email", sa.String(length=255), nullable=True))
            if "owner_phone" not in existing_cols:
                batch_op.add_column(sa.Column("owner_phone", sa.String(length=50), nullable=True))

    # 2. Leads buyer linkage columns
    if "leads" in existing_tables:
        existing_cols = {col["name"] for col in inspector.get_columns("leads")}
        with op.batch_alter_table("leads") as batch_op:
            if "buyer_user_id" not in existing_cols:
                batch_op.add_column(sa.Column("buyer_user_id", sa.Integer(), nullable=True))
            if "interested_property_id" not in existing_cols:
                batch_op.add_column(sa.Column("interested_property_id", sa.Integer(), nullable=True))
            if "enquiry_type" not in existing_cols:
                batch_op.add_column(sa.Column("enquiry_type", sa.String(length=32), nullable=False, server_default="general"))

    # 3. Appointments buyer linkage column
    if "appointments" in existing_tables:
        existing_cols = {col["name"] for col in inspector.get_columns("appointments")}
        with op.batch_alter_table("appointments") as batch_op:
            if "buyer_user_id" not in existing_cols:
                batch_op.add_column(sa.Column("buyer_user_id", sa.Integer(), nullable=True))

    # 4. KnowledgeDocument property linkage column
    if "knowledge_documents" in existing_tables:
        existing_cols = {col["name"] for col in inspector.get_columns("knowledge_documents")}
        with op.batch_alter_table("knowledge_documents") as batch_op:
            if "property_id" not in existing_cols:
                batch_op.add_column(sa.Column("property_id", sa.Integer(), nullable=True))

    # 5. property_media table
    if "property_media" not in existing_tables:
        op.create_table(
            "property_media",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("property_id", sa.Integer(), sa.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("agency_id", sa.Integer(), sa.ForeignKey("agencies.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("media_type", sa.String(length=32), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("file_url", sa.String(length=500), nullable=False),
            sa.Column("mime_type", sa.String(length=80), nullable=True),
            sa.Column("file_size_bytes", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )

    # 6. saved_properties table
    if "saved_properties" not in existing_tables:
        op.create_table(
            "saved_properties",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("property_id", sa.Integer(), sa.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.UniqueConstraint("user_id", "property_id", name="uq_saved_property_user_prop"),
        )

    # 7. saved_searches table
    if "saved_searches" not in existing_tables:
        op.create_table(
            "saved_searches",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
            sa.Column("title", sa.String(length=160), nullable=False),
            sa.Column("query_text", sa.String(length=255), nullable=True),
            sa.Column("filters_json", sa.Text(), nullable=False, server_default="{}"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )


def downgrade() -> None:
    op.drop_table("saved_searches")
    op.drop_table("saved_properties")
    op.drop_table("property_media")
