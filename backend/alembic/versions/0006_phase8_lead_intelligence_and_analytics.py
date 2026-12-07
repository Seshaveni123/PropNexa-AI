"""Phase 8: Lead score history, deal value tracking, and analytics indexes.

Revision ID: 0006_phase8_lead_intelligence_and_analytics
Revises: 0005_phase7_followups_appointments_and_notifications
Create Date: 2026-12-01 12:45:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0006_phase8_lead_intelligence_and_analytics"
down_revision: Union[str, None] = "0005_phase7_followups_appointments_and_notifications"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    # 1. Add deal_value, converted_at, and composite index to leads
    if "leads" in existing_tables:
        existing_cols = {col["name"] for col in inspector.get_columns("leads")}
        with op.batch_alter_table("leads") as batch_op:
            if "deal_value" not in existing_cols:
                batch_op.add_column(sa.Column("deal_value", sa.Float(), nullable=True))
            if "converted_at" not in existing_cols:
                batch_op.add_column(sa.Column("converted_at", sa.DateTime(timezone=True), nullable=True))

        existing_indexes = {ix["name"] for ix in inspector.get_indexes("leads")}
        if "ix_leads_agency_created" not in existing_indexes:
            try:
                op.create_index("ix_leads_agency_created", "leads", ["agency_id", "created_at"])
            except Exception:
                pass

    # 2. Add composite index to lead_activities
    if "lead_activities" in existing_tables:
        existing_indexes = {ix["name"] for ix in inspector.get_indexes("lead_activities")}
        if "ix_lead_activities_lead_type" not in existing_indexes:
            try:
                op.create_index("ix_lead_activities_lead_type", "lead_activities", ["lead_id", "activity_type"])
            except Exception:
                pass

    # 3. Create lead_score_history table
    if "lead_score_history" not in existing_tables:
        op.create_table(
            "lead_score_history",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("agency_id", sa.Integer(), nullable=False),
            sa.Column("lead_id", sa.Integer(), nullable=False),
            sa.Column("score", sa.Integer(), nullable=False),
            sa.Column("previous_score", sa.Integer(), nullable=True),
            sa.Column("category", sa.String(length=24), nullable=False),
            sa.Column("conversion_probability", sa.Float(), nullable=False, server_default="0.0"),
            sa.Column("prediction_method", sa.String(length=40), nullable=False, server_default="rule_based_estimate"),
            sa.Column("positive_factors_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("negative_factors_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("missing_info_json", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("explanation", sa.Text(), nullable=False, server_default=""),
            sa.Column("trigger_event", sa.String(length=80), nullable=False, server_default="recalculation"),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.ForeignKeyConstraint(["agency_id"], ["agencies.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="CASCADE"),
        )
        op.create_index("ix_lead_score_history_agency_id", "lead_score_history", ["agency_id"])
        op.create_index("ix_lead_score_history_lead_id", "lead_score_history", ["lead_id"])
        op.create_index("ix_lead_score_history_created_at", "lead_score_history", ["created_at"])


def downgrade() -> None:
    pass
