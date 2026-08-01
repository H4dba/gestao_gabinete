"""subcategorias, atribuição manual, anexos e notificações por e-mail

- subareas / subarea_members: segundo nível da taxonomia (subcategoria) e
  responsabilidade definida nesse nível.
- demand_assignees: atribuição manual de uma demanda a um usuário pelo admin.
- demand_attachments: anexos enviados pelo admin ou pelo responsável.
- demands: subarea_id/subarea_name (snapshot) e cep/demand_cep.
- agents: email e notify_all, para as notificações por e-mail.

Revision ID: 0002_subcat_atrib_notif
Revises: 0001_baseline
Create Date: 2026-07-31
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_subcat_atrib_notif"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "subareas",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("area_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("area_id", "name", name="uq_subarea_name"),
    )
    op.create_index(op.f("ix_subareas_id"), "subareas", ["id"])
    op.create_index(op.f("ix_subareas_area_id"), "subareas", ["area_id"])

    op.create_table(
        "subarea_members",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("subarea_id", sa.Integer(), nullable=False),
        sa.Column("agent_id", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("subarea_id", "agent_id", name="uq_subarea_member"),
    )
    op.create_index(op.f("ix_subarea_members_id"), "subarea_members", ["id"])
    op.create_index(op.f("ix_subarea_members_subarea_id"), "subarea_members", ["subarea_id"])
    op.create_index(op.f("ix_subarea_members_agent_id"), "subarea_members", ["agent_id"])

    op.create_table(
        "demand_assignees",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("demand_id", sa.Integer(), nullable=False),
        sa.Column("agent_id", sa.Integer(), nullable=False),
        sa.Column("assigned_by", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("demand_id", "agent_id", name="uq_demand_assignee"),
    )
    op.create_index(op.f("ix_demand_assignees_id"), "demand_assignees", ["id"])
    op.create_index(op.f("ix_demand_assignees_demand_id"), "demand_assignees", ["demand_id"])
    op.create_index(op.f("ix_demand_assignees_agent_id"), "demand_assignees", ["agent_id"])

    op.create_table(
        "demand_attachments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("demand_id", sa.Integer(), nullable=False),
        sa.Column("file_key", sa.String(), nullable=False),
        sa.Column("filename", sa.String(), nullable=True),
        sa.Column("content_type", sa.String(), nullable=True),
        sa.Column("uploaded_by", sa.String(), nullable=True),
        sa.Column("uploaded_by_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_demand_attachments_id"), "demand_attachments", ["id"])
    op.create_index(op.f("ix_demand_attachments_demand_id"), "demand_attachments", ["demand_id"])

    op.add_column("demands", sa.Column("subarea_id", sa.Integer(), nullable=True))
    op.add_column("demands", sa.Column("subarea_name", sa.String(), nullable=True))
    op.add_column("demands", sa.Column("cep", sa.String(), nullable=True))
    op.add_column("demands", sa.Column("demand_cep", sa.String(), nullable=True))
    op.create_index(op.f("ix_demands_subarea_id"), "demands", ["subarea_id"])

    op.add_column("agents", sa.Column("email", sa.String(), nullable=True))
    op.add_column(
        "agents",
        sa.Column("notify_all", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("agents", "notify_all")
    op.drop_column("agents", "email")

    op.drop_index(op.f("ix_demands_subarea_id"), table_name="demands")
    op.drop_column("demands", "demand_cep")
    op.drop_column("demands", "cep")
    op.drop_column("demands", "subarea_name")
    op.drop_column("demands", "subarea_id")

    op.drop_table("demand_attachments")
    op.drop_table("demand_assignees")
    op.drop_table("subarea_members")
    op.drop_table("subareas")
