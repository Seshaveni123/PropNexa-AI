"""Phase 6: Voice sessions, handoff requests, and call summary updates.

Revision ID: 0004_phase6_voice_and_handoff
Revises: 0003_phase5_knowledge_and_conversations
Create Date: 2026-11-30 19:30:00
"""
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_phase6_voice_and_handoff"
down_revision: Union[str, None] = "0003_phase5_knowledge_and_conversations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    # 1. Update conversation_sessions columns
    if "conversation_sessions" in existing_tables:
        existing_cols = {col["name"] for col in inspector.get_columns("conversation_sessions")}
        with op.batch_alter_table("conversation_sessions") as batch_op:
            if "status" not in existing_cols:
                batch_op.add_column(sa.Column("status", sa.String(length=30), nullable=False, server_default="in_progress"))
            if "duration_seconds" not in existing_cols:
                batch_op.add_column(sa.Column("duration_seconds", sa.Integer(), nullable=False, server_default="0"))
            if "handoff_status" not in existing_cols:
                batch_op.add_column(sa.Column("handoff_status", sa.String(length=30), nullable=True))
            if "handoff_reason" not in existing_cols:
                batch_op.add_column(sa.Column("handoff_reason", sa.Text(), nullable=True))
            if "assigned_rep_id" not in existing_cols:
                batch_op.add_column(sa.Column("assigned_rep_id", sa.Integer(), nullable=True))
            if "error_message" not in existing_cols:
                batch_op.add_column(sa.Column("error_message", sa.Text(), nullable=True))
            if "metadata_json" not in existing_cols:
                batch_op.add_column(sa.Column("metadata_json", sa.Text(), nullable=False, server_default="{}"))

    # 2. Update conversation_messages columns
    if "conversation_messages" in existing_tables:
        existing_cols = {col["name"] for col in inspector.get_columns("conversation_messages")}
        with op.batch_alter_table("conversation_messages") as batch_op:
            if "speaker_name" not in existing_cols:
                batch_op.add_column(sa.Column("speaker_name", sa.String(length=100), nullable=True))
            if "embedded_properties_json" not in existing_cols:
                batch_op.add_column(sa.Column("embedded_properties_json", sa.Text(), nullable=False, server_default="[]"))

    # 3. Update call_summaries columns
    if "call_summaries" in existing_tables:
        existing_cols = {col["name"] for col in inspector.get_columns("call_summaries")}
        with op.batch_alter_table("call_summaries") as batch_op:
            if "agency_id" not in existing_cols:
                batch_op.add_column(sa.Column("agency_id", sa.Integer(), nullable=True))
            if "properties_discussed_json" not in existing_cols:
                batch_op.add_column(sa.Column("properties_discussed_json", sa.Text(), nullable=False, server_default="[]"))
            if "questions_raised_json" not in existing_cols:
                batch_op.add_column(sa.Column("questions_raised_json", sa.Text(), nullable=False, server_default="[]"))

    # 4. Create handoff_requests table
    if "handoff_requests" not in existing_tables:
        op.create_table(
            "handoff_requests",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("agency_id", sa.Integer(), nullable=False),
            sa.Column("session_id", sa.String(length=80), nullable=False),
            sa.Column("lead_id", sa.Integer(), nullable=True),
            sa.Column("requested_by", sa.String(length=50), nullable=False, server_default="buyer"),
            sa.Column("reason", sa.String(length=120), nullable=False),
            sa.Column("status", sa.String(length=30), nullable=False, server_default="pending"),
            sa.Column("assigned_user_id", sa.Integer(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                default=lambda: datetime.now(timezone.utc),
            ),
            sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
            sa.ForeignKeyConstraint(["agency_id"], ["agencies.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["session_id"], ["conversation_sessions.session_id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["assigned_user_id"], ["users.id"], ondelete="SET NULL"),
        )
        op.create_index("ix_handoff_requests_agency_id", "handoff_requests", ["agency_id"])
        op.create_index("ix_handoff_requests_session_id", "handoff_requests", ["session_id"])
        op.create_index("ix_handoff_requests_status", "handoff_requests", ["status"])


def downgrade() -> None:
    pass
