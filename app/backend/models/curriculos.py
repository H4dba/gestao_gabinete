from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Integer, String

from core.database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class Curriculos(Base):
    """Curriculum of someone the mandate refers to the job market.

    Registered in the field by an agent; only the admin changes `status`.
    """

    __tablename__ = "curriculos"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)

    # Author (agent who registered it). Name kept as a snapshot for the Excel export.
    agent_id = Column(Integer, nullable=False, index=True)
    agent_name = Column(String, nullable=False)

    # Dados pessoais
    full_name = Column(String, nullable=False)
    birth_date = Column(String, nullable=True)  # ISO "YYYY-MM-DD"
    address = Column(String, nullable=True)
    neighborhood = Column(String, nullable=True, index=True)
    profession = Column(String, nullable=True, index=True)

    # Escolaridade (single choice) + the passport flags each one unlocks
    education = Column(String, nullable=False)
    passaporte_universitario = Column(Boolean, nullable=False, default=False)
    passaporte_tecnico = Column(Boolean, nullable=False, default=False)

    # Anexo do currículo (PDF, opcional)
    file_key = Column(String, nullable=True)  # key returned by the files endpoint
    filename = Column(String, nullable=True)
    content_type = Column(String, nullable=True)

    referred_by = Column(String, nullable=True)  # "Indicado por"

    # Lifecycle
    status = Column(String, nullable=False, default="aguardando_vaga", index=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class CurriculoStatusHistory(Base):
    """One row per status change of a curriculum, kept forever."""

    __tablename__ = "curriculo_status_history"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    curriculo_id = Column(Integer, nullable=False, index=True)
    from_status = Column(String, nullable=True)
    to_status = Column(String, nullable=False)
    changed_by = Column(String, nullable=True)  # admin/agent name snapshot
    created_at = Column(DateTime(timezone=True), default=_utcnow)
