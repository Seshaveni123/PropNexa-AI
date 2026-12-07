"""Phase 9: External integrations, communication history, automation, calendar sync, webhooks & jobs.

Revision ID: 0007_phase9_integrations_and_communications
Revises: 0006_phase8_lead_intelligence_and_analytics
Create Date: 2026-12-01 13:35:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_phase9_integrations_and_communications"
down_revision: Union[str, None] = "0006_phase8_lead_intelligence_and_analytics"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    # 1. Lead consent & opt-out columns
    if "leads" in existing_tables:
        existing_cols = {col["name"] for col in inspector.get_columns("leads")}
        with op.batch_alter_table("leads") as batch_op:
            if "whatsapp_opt_in" not in existing_cols:
                batch_op.add_column(sa.Column("whatsapp_opt_in", sa.Boolean(), nullable=False, server_default="1"))
            if "email_opt_in" not in existing_cols:
                batch_op.add_column(sa.Column("email_opt_in", sa.Boolean(), nullable=False, server_default="1"))
            if "opted_out" not in existing_cols:
                batch_op.add_column(sa.Column("opted_out", sa.Boolean(), nullable=False, server_default="0"))
            if "opted_out_reason" not in existing_cols:
                batch_op.add_column(sa.Column("opted_out_reason", sa.String(length=255), nullable=True))
            if "last_inbound_whatsapp_at" not in existing_cols:
                batch_op.add_column(sa.Column("last_inbound_whatsapp_at", sa.DateTime(timezone=True), nullable=True))

    # 2. integration_connections
    if "integration_connections" not in existing_tables:
        op.create_table(
            "integration_connections",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("agency_id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=True),
            sa.Column("provider", sa.String(length=40), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="not_connected"),
            sa.Column("display_label", sa.String(length=255), nullable=True),
            sa.Column("config_json", sa.Text(), nullable=False, server_default="{}"),
            sa.Column("encrypted_credentials", sa.Text(), nullable=True),
            sa.Column("token_expires_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_tested_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_error", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.ForeignKeyConstraint(["agency_id"], ["agencies.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        )
        op.create_index("ix_integration_connections_agency_id", "integration_connections", ["agency_id"])
        op.create_index("ix_integration_agency_provider", "integration_connections", ["agency_id", "provider"])

    # 3. communication_templates
    if "communication_templates" not in existing_tables:
        op.create_table(
            "communication_templates",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("agency_id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("channel", sa.String(length=24), nullable=False),
            sa.Column("category", sa.String(length=50), nullable=False, server_default="general"),
            sa.Column("subject", sa.String(length=255), nullable=True),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("provider_template_name", sa.String(length=160), nullable=True),
            sa.Column("language_code", sa.String(length=16), nullable=False, server_default="en"),
            sa.Column("approval_status", sa.String(length=32), nullable=False, server_default="approved"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default="1"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.ForeignKeyConstraint(["agency_id"], ["agencies.id"], ondelete="CASCADE"),
        )
        op.create_index("ix_communication_templates_agency_id", "communication_templates", ["agency_id"])

    # 4. communication_messages
    if "communication_messages" not in existing_tables:
        op.create_table(
            "communication_messages",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("agency_id", sa.Integer(), nullable=False),
            sa.Column("lead_id", sa.Integer(), nullable=True),
            sa.Column("user_id", sa.Integer(), nullable=True),
            sa.Column("template_id", sa.Integer(), nullable=True),
            sa.Column("channel", sa.String(length=24), nullable=False),
            sa.Column("direction", sa.String(length=16), nullable=False),
            sa.Column("provider", sa.String(length=40), nullable=False),
            sa.Column("recipient_address", sa.String(length=255), nullable=False),
            sa.Column("sender_address", sa.String(length=255), nullable=True),
            sa.Column("subject", sa.String(length=255), nullable=True),
            sa.Column("body", sa.Text(), nullable=False),
            sa.Column("template_name", sa.String(length=160), nullable=True),
            sa.Column("external_message_id", sa.String(length=180), nullable=True),
            sa.Column("idempotency_key", sa.String(length=160), nullable=True),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("retry_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("consent_verified", sa.Boolean(), nullable=False, server_default="1"),
            sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("delivered_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.ForeignKeyConstraint(["agency_id"], ["agencies.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["template_id"], ["communication_templates.id"], ondelete="SET NULL"),
        )
        op.create_index("ix_communication_messages_agency_id", "communication_messages", ["agency_id"])
        op.create_index("ix_communication_messages_lead_id", "communication_messages", ["lead_id"])
        op.create_index("ix_communication_messages_external_id", "communication_messages", ["external_message_id"])
        op.create_index("ix_communication_messages_status", "communication_messages", ["status"])

    # 5. automation_rules
    if "automation_rules" not in existing_tables:
        op.create_table(
            "automation_rules",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("agency_id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=160), nullable=False),
            sa.Column("trigger_event", sa.String(length=64), nullable=False),
            sa.Column("channel", sa.String(length=24), nullable=False),
            sa.Column("template_id", sa.Integer(), nullable=True),
            sa.Column("delay_minutes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("require_rep_review", sa.Boolean(), nullable=False, server_default="0"),
            sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default="0"),
            sa.Column("config_json", sa.Text(), nullable=False, server_default="{}"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.ForeignKeyConstraint(["agency_id"], ["agencies.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["template_id"], ["communication_templates.id"], ondelete="SET NULL"),
        )
        op.create_index("ix_automation_rules_agency_id", "automation_rules", ["agency_id"])
        op.create_index("ix_automation_rules_trigger", "automation_rules", ["trigger_event"])

    # 6. automation_execution_logs
    if "automation_execution_logs" not in existing_tables:
        op.create_table(
            "automation_execution_logs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("agency_id", sa.Integer(), nullable=False),
            sa.Column("rule_id", sa.Integer(), nullable=True),
            sa.Column("lead_id", sa.Integer(), nullable=True),
            sa.Column("appointment_id", sa.Integer(), nullable=True),
            sa.Column("followup_id", sa.Integer(), nullable=True),
            sa.Column("communication_message_id", sa.Integer(), nullable=True),
            sa.Column("status", sa.String(length=40), nullable=False),
            sa.Column("detail", sa.Text(), nullable=False, server_default=""),
            sa.Column("idempotency_key", sa.String(length=160), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.ForeignKeyConstraint(["agency_id"], ["agencies.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["rule_id"], ["automation_rules.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["lead_id"], ["leads.id"], ondelete="SET NULL"),
        )
        op.create_index("ix_automation_logs_agency_id", "automation_execution_logs", ["agency_id"])

    # 7. external_calendar_events
    if "external_calendar_events" not in existing_tables:
        op.create_table(
            "external_calendar_events",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("agency_id", sa.Integer(), nullable=False),
            sa.Column("user_id", sa.Integer(), nullable=True),
            sa.Column("appointment_id", sa.Integer(), nullable=False, unique=True),
            sa.Column("provider", sa.String(length=40), nullable=False, server_default="google_calendar"),
            sa.Column("calendar_id", sa.String(length=180), nullable=False, server_default="primary"),
            sa.Column("external_event_id", sa.String(length=255), nullable=True),
            sa.Column("sync_status", sa.String(length=32), nullable=False, server_default="pending"),
            sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_error", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.ForeignKeyConstraint(["agency_id"], ["agencies.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["appointment_id"], ["appointments.id"], ondelete="CASCADE"),
        )
        op.create_index("ix_ext_cal_agency_id", "external_calendar_events", ["agency_id"])
        op.create_index("ix_ext_cal_appt_id", "external_calendar_events", ["appointment_id"])

    # 8. webhook_events
    if "webhook_events" not in existing_tables:
        op.create_table(
            "webhook_events",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("agency_id", sa.Integer(), nullable=True),
            sa.Column("provider", sa.String(length=40), nullable=False),
            sa.Column("event_key", sa.String(length=180), nullable=False, unique=True),
            sa.Column("signature_valid", sa.Boolean(), nullable=False, server_default="0"),
            sa.Column("payload_json", sa.Text(), nullable=False),
            sa.Column("processed_status", sa.String(length=32), nullable=False, server_default="received"),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("received_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        )
        op.create_index("ix_webhook_events_event_key", "webhook_events", ["event_key"])

    # 9. background_jobs
    if "background_jobs" not in existing_tables:
        op.create_table(
            "background_jobs",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
            sa.Column("agency_id", sa.Integer(), nullable=False),
            sa.Column("job_type", sa.String(length=50), nullable=False),
            sa.Column("payload_json", sa.Text(), nullable=False, server_default="{}"),
            sa.Column("idempotency_key", sa.String(length=160), nullable=True),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="pending"),
            sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"),
            sa.Column("next_run_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.Column("last_error", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
            sa.ForeignKeyConstraint(["agency_id"], ["agencies.id"], ondelete="CASCADE"),
        )
        op.create_index("ix_background_jobs_agency_status", "background_jobs", ["agency_id", "status"])


def downgrade() -> None:
    pass
