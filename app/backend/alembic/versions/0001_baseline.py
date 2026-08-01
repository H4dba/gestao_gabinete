"""baseline: schema atual do Painel do Mandato

Rebaseline. As revisões anteriores descreviam um schema que não existe mais
(agents.password, demands.category/subcategory/user_id) e nunca criaram areas,
area_members, sessions, status_history, feedbacks nem demand_reads — na prática
o schema vinha de Base.metadata.create_all no startup.

Bancos que já foram criados por create_all devem ser marcados com
`alembic stamp 0001_baseline` antes do primeiro upgrade; é o que
scripts/db_upgrade.py faz automaticamente.

Revision ID: 0001_baseline
Revises:
Create Date: 2026-07-31
"""

import sqlalchemy as sa
from alembic import op

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "agents",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("username", sa.String(), nullable=False),
        sa.Column("pin", sa.String(), nullable=True),
        sa.Column("password_hash", sa.String(), nullable=True),
        sa.Column("role", sa.String(), nullable=False),
        sa.Column("failed_attempts", sa.Integer(), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_agents_id"), "agents", ["id"])
    op.create_index(op.f("ix_agents_username"), "agents", ["username"])

    op.create_table(
        "demands",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("agent_id", sa.Integer(), nullable=False),
        sa.Column("agent_name", sa.String(), nullable=False),
        sa.Column("requester_name", sa.String(), nullable=False),
        sa.Column("requester_birthdate", sa.String(), nullable=True),
        sa.Column("requester_phone", sa.String(), nullable=False),
        sa.Column("has_whatsapp", sa.Boolean(), nullable=True),
        sa.Column("accepts_updates", sa.Boolean(), nullable=True),
        sa.Column("address", sa.String(), nullable=False),
        sa.Column("neighborhood", sa.String(), nullable=True),
        sa.Column("district", sa.String(), nullable=True),
        sa.Column("reference_point", sa.String(), nullable=True),
        sa.Column("demand_same_address", sa.Boolean(), nullable=True),
        sa.Column("demand_address", sa.String(), nullable=True),
        sa.Column("demand_neighborhood", sa.String(), nullable=True),
        sa.Column("demand_district", sa.String(), nullable=True),
        sa.Column("demand_reference_point", sa.String(), nullable=True),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("area_id", sa.Integer(), nullable=True),
        sa.Column("area_name", sa.String(), nullable=True),
        sa.Column("photo_keys", sa.String(), nullable=True),
        sa.Column("is_at_location", sa.Boolean(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("status", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_demands_id"), "demands", ["id"])
    op.create_index(op.f("ix_demands_agent_id"), "demands", ["agent_id"])
    op.create_index(op.f("ix_demands_area_id"), "demands", ["area_id"])

    op.create_table(
        "areas",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_areas_id"), "areas", ["id"])
    op.create_index(op.f("ix_areas_name"), "areas", ["name"], unique=True)

    op.create_table(
        "area_members",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("area_id", sa.Integer(), nullable=False),
        sa.Column("agent_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("area_id", "agent_id", name="uq_area_member"),
    )
    op.create_index(op.f("ix_area_members_id"), "area_members", ["id"])
    op.create_index(op.f("ix_area_members_area_id"), "area_members", ["area_id"])
    op.create_index(op.f("ix_area_members_agent_id"), "area_members", ["agent_id"])

    op.create_table(
        "sessions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("token", sa.String(), nullable=False),
        sa.Column("agent_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_sessions_id"), "sessions", ["id"])
    op.create_index(op.f("ix_sessions_token"), "sessions", ["token"], unique=True)
    op.create_index(op.f("ix_sessions_agent_id"), "sessions", ["agent_id"])

    op.create_table(
        "status_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("demand_id", sa.Integer(), nullable=False),
        sa.Column("from_status", sa.String(), nullable=True),
        sa.Column("to_status", sa.String(), nullable=False),
        sa.Column("changed_by", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_status_history_id"), "status_history", ["id"])
    op.create_index(op.f("ix_status_history_demand_id"), "status_history", ["demand_id"])

    op.create_table(
        "feedbacks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("demand_id", sa.Integer(), nullable=False),
        sa.Column("author", sa.String(), nullable=True),
        sa.Column("message", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_feedbacks_id"), "feedbacks", ["id"])
    op.create_index(op.f("ix_feedbacks_demand_id"), "feedbacks", ["demand_id"])

    op.create_table(
        "demand_reads",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("agent_id", sa.Integer(), nullable=False),
        sa.Column("demand_id", sa.Integer(), nullable=False),
        sa.Column("last_seen_status", sa.String(), nullable=True),
        sa.Column("last_seen_feedback_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_demand_reads_id"), "demand_reads", ["id"])
    op.create_index(op.f("ix_demand_reads_agent_id"), "demand_reads", ["agent_id"])
    op.create_index(op.f("ix_demand_reads_demand_id"), "demand_reads", ["demand_id"])


def downgrade() -> None:
    op.drop_table("demand_reads")
    op.drop_table("feedbacks")
    op.drop_table("status_history")
    op.drop_table("sessions")
    op.drop_table("area_members")
    op.drop_table("areas")
    op.drop_table("demands")
    op.drop_table("agents")
