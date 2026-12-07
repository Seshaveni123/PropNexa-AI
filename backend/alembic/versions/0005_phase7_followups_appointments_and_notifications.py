"""Phase 7: Follow-ups, appointment upgrades, and in-app notifications.

Revision ID: 0005_phase7_followups_appointments_and_notifications
Revises: 0004_phase6_voice_and_handoff
Create Date: 2026-11-30 20:00:00
"""
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_phase7_followups_appointments_and_notifications"
down_revision: Union[str, None] = "0004_phase6_voice_and_handoff"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    # 1. Update appointments columns
    if "appointments" in existing_tables:
        existing_cols = {col["name"] for col in inspector.get_columns("appointments")}
        with op.batch_alter_table("appointments") as batch_op:
            if "agency_id" not in existing_cols:
                batch_op.add_column(
                    sa.Column("agency_id", sa.Integer(), nullable=False, server_default="1")
                )
            if "property_id" not in existing_cols:
                batch_op.add_column(
                    sa.Column("property_id", sa.Integer(), nullable=True)
                )
            if "assigned_rep_id" not in existing_cols:
                batch_op.add_column(
                    sa.Column("assigned_rep_id", sa.Integer(), nullable=True)
                )
            if "appointment_type" not in existing_cols:
                batch_op.add_column(
                    sa.Column("appointment_type", sa.String(length=50), nullable=False, server_default="site_visit")
                )
            if "end_time" not in existing_cols:
                batch_op.add_column(
                    sa.Column("end_time", sa.String(length=20), nullable=True)
                )
            if "location" not in existing_cols:
                batch_op.add_column(
                    sa.Column("location", sa.String(length=255), nullable=True)
                )
            if "notes" not in existing_cols:
                batch_op.add_column(
                    sa.Column("notes", sa.Text(), nullable=True)
                )
            if "reminder_minutes_before" not in existing_cols:
                batch_op.add_column(
                    sa.Column("reminder_minutes_before", sa.Integer(), nullable=False, server_default="60")
                )
            if "updated_at" not in existing_cols:
                batch_op.add_column(
                    sa.Column(
                        "updated_at",
                        sa.DateTime(timezone=True),
                        nullable=False,
                        server_default=sa.text("CURRENT_TIMESTAMP"),
                    )
                )

        existing_indexes = {ix["name"] for ix in inspector.get_indexes("appointments")}
        if "ix_appointments_agency_id" not in existing_indexes:
            try:
                op.create_index("ix_appointments_agency_id", "appointments", ["agency_id"])
            except Exception:
                pass
        if "ix_appointments_property_id" not in existing_indexes:
            try:
                op.create_index("ix_appointments_property_id", "appointments", ["property_id"])
            except Exception:
                pass
        if "ix_appointments_assigned_rep_id" not in existing_indexes:
            try:
                op.create_index("ix_appointments_assigned_rep_id", "appointments", ["assigned_rep_id"])
            except Exception:
                pass

    # 2. Create follow_ups table
    if "follow_ups" not in existing_tables:
        op.create_table(
            "follow_ups",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("agency_id", sa.Integer(), nullable=False),
            sa.Column("lead_id", sa.Integer(), nullable=False),
            sa.Column("assigned_rep_id", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("followup_type", sa.String(length=50), nullable=False, server_default="call"),
            sa.Column("scheduled_date", sa.String(length=20), nullable=False),
            sa.Column("scheduled_time", sa.String(length=20), nullable=False, server_default="10:00"),
            sa.Column("priority", sa.String(length=20), nullable=False, server_default="medium"),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
            sa.Column("reminder_minutes_before", sa.Integer(), nullable=False, server_default="60"),
            sa.Column("completion_notes", sa.Text(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.ForeignKeyConstraint(["agency_id"], ["agencies.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["assigned_rep_id"], ["users.id"], ondelete="SET NULL"),
        )
        op.create_index("ix_follow_ups_agency_id", "follow_ups", ["agency_id"])
        op.create_index("ix_follow_ups_lead_id", "follow_ups", ["lead_id"])
        op.create_index("ix_follow_ups_assigned_rep_id", "follow_ups", ["assigned_rep_id"])
        op.create_index("ix_follow_ups_scheduled_date", "follow_ups", ["scheduled_date"])
        op.create_index("ix_follow_ups_status", "follow_ups", ["status"])

    # 3. Create notifications table
    if "notifications" not in existing_tables:
        op.create_table(
            "notifications",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("agency_id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("category", sa.String(length=50), nullable=False, server_default="general"),
            sa.Column("priority", sa.String(length=20), nullable=False, server_default="medium"),
            sa.Column("link_url", sa.String(length=255), nullable=True),
            sa.Column("is_read", sa.Boolean(), nullable=False, server_default="0"),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.ForeignKeyConstraint(["agency_id"], ["agencies.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        )
        op.create_index("ix_notifications_agency_id", "notifications", ["agency_id"])
        op.create_index("ix_notifications_user_id", "notifications", ["user_id"])
        op.create_index("ix_notifications_is_read", "notifications", ["is_read"])


def downgrade() -> None:
    pass
