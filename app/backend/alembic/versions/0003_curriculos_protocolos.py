"""currículos e protocolos

- curriculos: cadastro de pessoas encaminhadas ao mercado de trabalho, com
  escolaridade, passaportes, anexo em PDF e situação profissional.
- curriculo_status_history: uma linha por mudança de status do currículo.
- protocolos: título, ementa e PDF, cadastrados pelo agente.
- protocolo_movements: histórico de movimentação (texto + PDF), lançado pelo admin.

Revision ID: 0003_curriculos_protocolos
Revises: 0002_subcat_atrib_notif
Create Date: 2026-08-01
"""

import sqlalchemy as sa
from alembic import op

revision = "0003_curriculos_protocolos"
down_revision = "0002_subcat_atrib_notif"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "curriculos",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("agent_id", sa.Integer(), nullable=False),
        sa.Column("agent_name", sa.String(), nullable=False),
        sa.Column("full_name", sa.String(), nullable=False),
        sa.Column("birth_date", sa.String(), nullable=True),
        sa.Column("address", sa.String(), nullable=True),
        sa.Column("neighborhood", sa.String(), nullable=True),
        sa.Column("profession", sa.String(), nullable=True),
        sa.Column("education", sa.String(), nullable=False),
        sa.Column("passaporte_universitario", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("passaporte_tecnico", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("file_key", sa.String(), nullable=True),
        sa.Column("filename", sa.String(), nullable=True),
        sa.Column("content_type", sa.String(), nullable=True),
        sa.Column("referred_by", sa.String(), nullable=True),
        sa.Column("status", sa.String(), nullable=False, server_default="aguardando_vaga"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_curriculos_id"), "curriculos", ["id"])
    op.create_index(op.f("ix_curriculos_agent_id"), "curriculos", ["agent_id"])
    op.create_index(op.f("ix_curriculos_neighborhood"), "curriculos", ["neighborhood"])
    op.create_index(op.f("ix_curriculos_profession"), "curriculos", ["profession"])
    op.create_index(op.f("ix_curriculos_status"), "curriculos", ["status"])

    op.create_table(
        "curriculo_status_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("curriculo_id", sa.Integer(), nullable=False),
        sa.Column("from_status", sa.String(), nullable=True),
        sa.Column("to_status", sa.String(), nullable=False),
        sa.Column("changed_by", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_curriculo_status_history_id"), "curriculo_status_history", ["id"])
    op.create_index(
        op.f("ix_curriculo_status_history_curriculo_id"),
        "curriculo_status_history",
        ["curriculo_id"],
    )

    op.create_table(
        "protocolos",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("agent_id", sa.Integer(), nullable=False),
        sa.Column("agent_name", sa.String(), nullable=False),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("summary", sa.String(), nullable=False),
        sa.Column("file_key", sa.String(), nullable=True),
        sa.Column("filename", sa.String(), nullable=True),
        sa.Column("content_type", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_protocolos_id"), "protocolos", ["id"])
    op.create_index(op.f("ix_protocolos_agent_id"), "protocolos", ["agent_id"])

    op.create_table(
        "protocolo_movements",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("protocolo_id", sa.Integer(), nullable=False),
        sa.Column("description", sa.String(), nullable=False),
        sa.Column("file_key", sa.String(), nullable=True),
        sa.Column("filename", sa.String(), nullable=True),
        sa.Column("content_type", sa.String(), nullable=True),
        sa.Column("author", sa.String(), nullable=True),
        sa.Column("author_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_protocolo_movements_id"), "protocolo_movements", ["id"])
    op.create_index(
        op.f("ix_protocolo_movements_protocolo_id"), "protocolo_movements", ["protocolo_id"]
    )


def downgrade() -> None:
    op.drop_table("protocolo_movements")
    op.drop_table("protocolos")
    op.drop_table("curriculo_status_history")
    op.drop_table("curriculos")
