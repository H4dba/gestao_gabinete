from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String

from core.database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class Protocolos(Base):
    """A protocol filed by an agent. The admin records its progress as
    free-text movements (see ProtocoloMovements)."""

    __tablename__ = "protocolos"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)

    # Author (agent who filed it); name kept as a snapshot.
    agent_id = Column(Integer, nullable=False, index=True)
    agent_name = Column(String, nullable=False)

    title = Column(String, nullable=False)
    summary = Column(String, nullable=False)  # ementa

    # PDF do protocolo (opcional)
    file_key = Column(String, nullable=True)
    filename = Column(String, nullable=True)
    content_type = Column(String, nullable=True)

    created_at = Column(DateTime(timezone=True), default=_utcnow)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class ProtocoloMovements(Base):
    """Histórico de movimentação: append-only, written by the admin. Each
    movement is free text plus an optional PDF."""

    __tablename__ = "protocolo_movements"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    protocolo_id = Column(Integer, nullable=False, index=True)
    description = Column(String, nullable=False)

    file_key = Column(String, nullable=True)
    filename = Column(String, nullable=True)
    content_type = Column(String, nullable=True)

    author = Column(String, nullable=True)  # admin name snapshot
    author_id = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)
