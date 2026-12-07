"""Phase 3: Lead real estate fields, multi-agency link, and lead activity history.

Revision ID: 0002_phase3_leads_and_activities
Revises: 0001_phase2_multi_agency
Create Date: 2026-11-30 12:55:00
"""
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_phase3_leads_and_activities"
down_revision: Union[str, None] = "0001_phase2_multi_agency"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "leads" in existing_tables:
        existing_cols = {col["name"] for col in inspector.get_columns("leads")}

        with op.batch_alter_table("leads") as batch_op:
            if "agency_id" not in existing_cols:
                batch_op.add_column(sa.Column("agency_id", sa.Integer(), nullable=True))
                batch_op.create_index("ix_leads_agency_id", ["agency_id"])
                batch_op.create_foreign_key(
                    "fk_leads_agency_id_agencies",
                    "agencies",
                    ["agency_id"],
                    ["id"],
                    ondelete="CASCADE",
                )
            if "full_name" not in existing_cols:
                batch_op.add_column(sa.Column("full_name", sa.String(length=160), nullable=True))
            if "phone_number" not in existing_cols:
                batch_op.add_column(sa.Column("phone_number", sa.String(length=50), nullable=True))
            if "whatsapp_number" not in existing_cols:
                batch_op.add_column(sa.Column("whatsapp_number", sa.String(length=50), nullable=True))
            if "budget_min" not in existing_cols:
                batch_op.add_column(sa.Column("budget_min", sa.Float(), nullable=True))
            if "budget_max" not in existing_cols:
                batch_op.add_column(sa.Column("budget_max", sa.Float(), nullable=True))
            if "preferred_city" not in existing_cols:
                batch_op.add_column(sa.Column("preferred_city", sa.String(length=100), nullable=True))
            if "preferred_locality" not in existing_cols:
                batch_op.add_column(sa.Column("preferred_locality", sa.String(length=160), nullable=True))
            if "preferred_property_type" not in existing_cols:
                batch_op.add_column(sa.Column("preferred_property_type", sa.String(length=60), nullable=True))
            if "preferred_bhk" not in existing_cols:
                batch_op.add_column(sa.Column("preferred_bhk", sa.String(length=24), nullable=True))
            if "preferred_area_min" not in existing_cols:
                batch_op.add_column(sa.Column("preferred_area_min", sa.Float(), nullable=True))
            if "preferred_area_max" not in existing_cols:
                batch_op.add_column(sa.Column("preferred_area_max", sa.Float(), nullable=True))
            if "purpose" not in existing_cols:
                batch_op.add_column(
                    sa.Column("purpose", sa.String(length=32), nullable=False, server_default="buy")
                )
            if "lead_source" not in existing_cols:
                batch_op.add_column(
                    sa.Column("lead_source", sa.String(length=50), nullable=False, server_default="website")
                )
            if "lead_status" not in existing_cols:
                batch_op.add_column(
                    sa.Column("lead_status", sa.String(length=40), nullable=False, server_default="new")
                )
            if "lead_temperature" not in existing_cols:
                batch_op.add_column(
                    sa.Column("lead_temperature", sa.String(length=20), nullable=False, server_default="warm")
                )
            if "assigned_rep_id" not in existing_cols:
                batch_op.add_column(sa.Column("assigned_rep_id", sa.Integer(), nullable=True))
                batch_op.create_index("ix_leads_assigned_rep_id", ["assigned_rep_id"])
                batch_op.create_foreign_key(
                    "fk_leads_assigned_rep_id_users",
                    "users",
                    ["assigned_rep_id"],
                    ["id"],
                    ondelete="SET NULL",
                )
            if "notes" not in existing_cols:
                batch_op.add_column(sa.Column("notes", sa.Text(), nullable=True))
            if "is_demo" not in existing_cols:
                batch_op.add_column(
                    sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("0"))
                )

        # Backfill existing leads with default agency_id (1 if exists), full_name = name, phone_number = phone
        agency_res = bind.execute(sa.text("SELECT id FROM agencies ORDER BY id ASC LIMIT 1")).fetchone()
        default_agency_id = agency_res[0] if agency_res else 1

        bind.execute(
            sa.text(
                f"""
                UPDATE leads
                SET agency_id = COALESCE(agency_id, {default_agency_id}),
                    full_name = COALESCE(full_name, name),
                    phone_number = COALESCE(phone_number, phone),
                    lead_temperature = CASE
                        WHEN UPPER(COALESCE(lead_category, '')) = 'HOT' THEN 'hot'
                        WHEN UPPER(COALESCE(lead_category, '')) = 'COLD' THEN 'cold'
                        ELSE 'warm'
                    END,
                    lead_status = COALESCE(lead_status, 'new')
                WHERE agency_id IS NULL OR full_name IS NULL
                """
            )
        )

    # Create lead_activities table
    if "lead_activities" not in existing_tables:
        op.create_table(
            "lead_activities",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("agency_id", sa.Integer(), nullable=False),
            sa.Column("lead_id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=True),
            sa.Column("activity_type", sa.String(length=50), nullable=False),
            sa.Column("title", sa.String(length=255), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("details_json", sa.Text(), nullable=False, server_default="{}"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.ForeignKeyConstraint(
                ["agency_id"],
                ["agencies.id"],
                name="fk_lead_activities_agency_id_agencies",
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(
                ["lead_id"],
                ["leads.id"],
                name="fk_lead_activities_lead_id_leads",
                ondelete="CASCADE",
            ),
            sa.ForeignKeyConstraint(
                ["user_id"],
                ["users.id"],
                name="fk_lead_activities_user_id_users",
                ondelete="SET NULL",
            ),
        )
        op.create_index("ix_lead_activities_id", "lead_activities", ["id"])
        op.create_index("ix_lead_activities_agency_id", "lead_activities", ["agency_id"])
        op.create_index("ix_lead_activities_lead_id", "lead_activities", ["lead_id"])
        op.create_index("ix_lead_activities_user_id", "lead_activities", ["user_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "lead_activities" in existing_tables:
        op.drop_table("lead_activities")

    if "leads" in existing_tables:
        with op.batch_alter_table("leads") as batch_op:
            for col in [
                "is_demo",
                "notes",
                "assigned_rep_id",
                "lead_temperature",
                "lead_status",
                "lead_source",
                "purpose",
                "preferred_area_max",
                "preferred_area_min",
                "preferred_bhk",
                "preferred_property_type",
                "preferred_locality",
                "preferred_city",
                "budget_max",
                "budget_min",
                "whatsapp_number",
                "phone_number",
                "full_name",
                "agency_id",
            ]:
                try:
                    batch_op.drop_column(col)
                except Exception:
                    pass
