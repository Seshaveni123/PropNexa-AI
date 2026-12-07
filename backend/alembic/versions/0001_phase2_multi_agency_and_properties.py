"""Phase 2: Multi-agency architecture, user agency_id, properties & property_images.

Revision ID: 0001_phase2_multi_agency
Revises:
Create Date: 2026-11-29 16:42:00
"""
from datetime import datetime, timezone
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_phase2_multi_agency"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "agencies" not in existing_tables:
        op.create_table(
            "agencies",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("agency_name", sa.String(length=160), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=True),
            sa.Column("phone", sa.String(length=50), nullable=True),
            sa.Column("address", sa.Text(), nullable=True),
            sa.Column("city", sa.String(length=100), nullable=True),
            sa.Column("logo", sa.String(length=500), nullable=True),
            sa.Column(
                "subscription_status",
                sa.String(length=32),
                nullable=False,
                server_default="active",
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_agencies_id", "agencies", ["id"])
        op.create_index("ix_agencies_agency_name", "agencies", ["agency_name"])

    if "users" in existing_tables:
        user_cols = {col["name"] for col in inspector.get_columns("users")}
        if "agency_id" not in user_cols:
            with op.batch_alter_table("users") as batch_op:
                batch_op.add_column(sa.Column("agency_id", sa.Integer(), nullable=True))
                batch_op.create_index("ix_users_agency_id", ["agency_id"])
                batch_op.create_foreign_key(
                    "fk_users_agency_id_agencies",
                    "agencies",
                    ["agency_id"],
                    ["id"],
                    ondelete="RESTRICT",
                )

        # Backfill existing users into agency records without losing any data
        now = datetime.now(timezone.utc)
        rows = bind.execute(
            sa.text("SELECT id, email, company, agency_id FROM users ORDER BY id ASC")
        ).fetchall()
        company_to_agency_id: dict[str, int] = {}
        for user_id, email, company, current_agency_id in rows:
            if current_agency_id is not None:
                continue
            agency_name = (company or "").strip() or "PropNexa Default Agency"
            key = agency_name.lower()
            if key not in company_to_agency_id:
                existing_ag = bind.execute(
                    sa.text(
                        "SELECT id FROM agencies WHERE lower(agency_name) = :name LIMIT 1"
                    ),
                    {"name": key},
                ).fetchone()
                if existing_ag:
                    company_to_agency_id[key] = int(existing_ag[0])
                else:
                    res = bind.execute(
                        sa.text(
                            "INSERT INTO agencies (agency_name, email, subscription_status, created_at, updated_at) "
                            "VALUES (:name, :email, 'active', :created_at, :updated_at)"
                        ),
                        {
                            "name": agency_name,
                            "email": email,
                            "created_at": now,
                            "updated_at": now,
                        },
                    )
                    company_to_agency_id[key] = int(res.lastrowid)
            bind.execute(
                sa.text("UPDATE users SET agency_id = :aid WHERE id = :uid"),
                {"aid": company_to_agency_id[key], "uid": user_id},
            )

    if "properties" not in existing_tables:
        op.create_table(
            "properties",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "agency_id",
                sa.Integer(),
                sa.ForeignKey("agencies.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("property_title", sa.String(length=200), nullable=False),
            sa.Column("project_name", sa.String(length=160), nullable=False),
            sa.Column("developer_name", sa.String(length=160), nullable=True),
            sa.Column("property_type", sa.String(length=60), nullable=False),
            sa.Column("BHK", sa.String(length=24), nullable=True),
            sa.Column("built_up_area", sa.Float(), nullable=True),
            sa.Column("carpet_area", sa.Float(), nullable=True),
            sa.Column("price", sa.Numeric(14, 2), nullable=False),
            sa.Column("price_per_sqft", sa.Float(), nullable=True),
            sa.Column("city", sa.String(length=100), nullable=False),
            sa.Column("locality", sa.String(length=160), nullable=False),
            sa.Column("full_address", sa.Text(), nullable=True),
            sa.Column("latitude", sa.Float(), nullable=True),
            sa.Column("longitude", sa.Float(), nullable=True),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("amenities", sa.Text(), nullable=False, server_default="[]"),
            sa.Column("furnishing_status", sa.String(length=60), nullable=True),
            sa.Column(
                "possession_status",
                sa.String(length=60),
                nullable=False,
                server_default="Ready to Move",
            ),
            sa.Column("possession_date", sa.String(length=40), nullable=True),
            sa.Column("RERA_number", sa.String(length=120), nullable=True),
            sa.Column(
                "property_status",
                sa.String(length=40),
                nullable=False,
                server_default="Available",
            ),
            sa.Column(
                "featured", sa.Boolean(), nullable=False, server_default=sa.false()
            ),
            sa.Column(
                "is_demo", sa.Boolean(), nullable=False, server_default=sa.false()
            ),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_properties_id", "properties", ["id"])
        op.create_index("ix_properties_agency_id", "properties", ["agency_id"])
        op.create_index("ix_properties_property_title", "properties", ["property_title"])
        op.create_index("ix_properties_project_name", "properties", ["project_name"])
        op.create_index("ix_properties_property_type", "properties", ["property_type"])
        op.create_index("ix_properties_BHK", "properties", ["BHK"])
        op.create_index("ix_properties_price", "properties", ["price"])
        op.create_index("ix_properties_city", "properties", ["city"])
        op.create_index("ix_properties_locality", "properties", ["locality"])
        op.create_index("ix_properties_possession_status", "properties", ["possession_status"])
        op.create_index("ix_properties_property_status", "properties", ["property_status"])
        op.create_index("ix_properties_is_demo", "properties", ["is_demo"])
        op.create_index("ix_properties_created_at", "properties", ["created_at"])
        op.create_index(
            "ix_properties_agency_city_type",
            "properties",
            ["agency_id", "city", "property_type"],
        )
        op.create_index(
            "ix_properties_agency_status_price",
            "properties",
            ["agency_id", "property_status", "price"],
        )

    if "property_images" not in existing_tables:
        op.create_table(
            "property_images",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "property_id",
                sa.Integer(),
                sa.ForeignKey("properties.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column(
                "agency_id",
                sa.Integer(),
                sa.ForeignKey("agencies.id", ondelete="CASCADE"),
                nullable=False,
            ),
            sa.Column("image_url", sa.String(length=500), nullable=False),
            sa.Column("caption", sa.String(length=200), nullable=True),
            sa.Column(
                "is_primary", sa.Boolean(), nullable=False, server_default=sa.false()
            ),
            sa.Column(
                "is_demo", sa.Boolean(), nullable=False, server_default=sa.false()
            ),
            sa.Column("mime_type", sa.String(length=64), nullable=True),
            sa.Column("file_size_bytes", sa.Integer(), nullable=True),
            sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_property_images_id", "property_images", ["id"])
        op.create_index("ix_property_images_property_id", "property_images", ["property_id"])
        op.create_index("ix_property_images_agency_id", "property_images", ["agency_id"])


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    existing_tables = set(inspector.get_table_names())

    if "property_images" in existing_tables:
        op.drop_table("property_images")
    if "properties" in existing_tables:
        op.drop_table("properties")

    if "users" in existing_tables:
        user_cols = {col["name"] for col in inspector.get_columns("users")}
        if "agency_id" in user_cols:
            with op.batch_alter_table("users") as batch_op:
                batch_op.drop_constraint("fk_users_agency_id_agencies", type_="foreignkey")
                batch_op.drop_index("ix_users_agency_id")
                batch_op.drop_column("agency_id")

    if "agencies" in existing_tables:
        op.drop_table("agencies")
