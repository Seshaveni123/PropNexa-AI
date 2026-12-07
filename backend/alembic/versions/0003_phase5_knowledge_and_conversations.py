"""Phase 5: Knowledge documents table and agency conversation sessions.

Revision ID: 0003_phase5_knowledge_and_conversations
Revises: 0002_phase3_leads_and_activities
Create Date: 2026-11-30 18:40:00
"""
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_phase5_knowledge_and_conversations"
down_revision: Union[str, None] = "0002_phase3_leads_and_activities"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    # 1. Add agency_id to conversation_sessions
    if "conversation_sessions" in existing_tables:
        existing_cols = {col["name"] for col in inspector.get_columns("conversation_sessions")}
        if "agency_id" not in existing_cols:
            with op.batch_alter_table("conversation_sessions") as batch_op:
                batch_op.add_column(sa.Column("agency_id", sa.Integer(), nullable=True))
                batch_op.create_index("ix_conversation_sessions_agency_id", ["agency_id"])

    # 2. Create knowledge_documents table if not exists
    if "knowledge_documents" not in existing_tables:
        op.create_table(
            "knowledge_documents",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("agency_id", sa.Integer(), nullable=False),
            sa.Column("filename", sa.String(length=160), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("category", sa.String(length=60), nullable=False, server_default="General"),
            sa.Column("file_type", sa.String(length=20), nullable=False),
            sa.Column("file_size", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("character_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(length=30), nullable=False, server_default="indexed"),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("created_by_user_id", sa.Integer(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                default=lambda: datetime.now(timezone.utc),
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                default=lambda: datetime.now(timezone.utc),
            ),
            sa.ForeignKeyConstraint(
                ["agency_id"],
                ["agencies.id"],
                name="fk_knowledge_documents_agency_id_agencies",
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(
                ["created_by_user_id"],
                ["users.id"],
                name="fk_knowledge_documents_user_id_users",
            ),
        )
        op.create_index(
            "ix_knowledge_documents_agency_id", "knowledge_documents", ["agency_id"]
        )
        op.create_index(
            "ix_knowledge_documents_category", "knowledge_documents", ["category"]
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "knowledge_documents" in existing_tables:
        op.drop_table("knowledge_documents")

    if "conversation_sessions" in existing_tables:
        existing_cols = {col["name"] for col in inspector.get_columns("conversation_sessions")}
        if "agency_id" in existing_cols:
            with op.batch_alter_table("conversation_sessions") as batch_op:
                batch_op.drop_index("ix_conversation_sessions_agency_id")
                batch_op.drop_column("agency_id")
