from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String

from core.database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class StatusHistory(Base):
    """One row per status change, kept forever."""

    __tablename__ = "status_history"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    demand_id = Column(Integer, nullable=False, index=True)
    from_status = Column(String, nullable=True)
    to_status = Column(String, nullable=False)
    changed_by = Column(String, nullable=True)  # admin name
    created_at = Column(DateTime(timezone=True), default=_utcnow)


class Feedbacks(Base):
    """Multiple admin feedbacks per demand (append only)."""

    __tablename__ = "feedbacks"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    demand_id = Column(Integer, nullable=False, index=True)
    author = Column(String, nullable=True)
    message = Column(String, nullable=False)
    created_at = Column(DateTime(timezone=True), default=_utcnow)


class DemandReads(Base):
    """Tracks, per agent, the last seen state of a demand so we can show a
    'new'/unread marker when status or feedback changes."""

    __tablename__ = "demand_reads"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    agent_id = Column(Integer, nullable=False, index=True)
    demand_id = Column(Integer, nullable=False, index=True)
    last_seen_status = Column(String, nullable=True)
    last_seen_feedback_at = Column(DateTime(timezone=True), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)
