from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String, UniqueConstraint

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


class DemandAttachments(Base):
    """Documents, photos or videos attached to a demand by the responsible
    (area member) or an admin, typically while resolving the task."""

    __tablename__ = "demand_attachments"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    demand_id = Column(Integer, nullable=False, index=True)
    file_key = Column(String, nullable=False)  # key returned by the files endpoint
    filename = Column(String, nullable=True)  # original filename (for display/download)
    content_type = Column(String, nullable=True)
    uploaded_by = Column(String, nullable=True)  # agent name snapshot
    uploaded_by_id = Column(Integer, nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)


class DemandAssignees(Base):
    """Manual assignment of a demand to a specific agent, made by the admin.
    Adds to (never replaces) the responsibles derived from the demand's
    category/subcategory."""

    __tablename__ = "demand_assignees"
    __table_args__ = (
        UniqueConstraint("demand_id", "agent_id", name="uq_demand_assignee"),
        {"extend_existing": True},
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    demand_id = Column(Integer, nullable=False, index=True)
    agent_id = Column(Integer, nullable=False, index=True)
    assigned_by = Column(String, nullable=True)  # admin name snapshot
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
