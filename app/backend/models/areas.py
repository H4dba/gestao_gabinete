from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Integer, String, UniqueConstraint

from core.database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class Areas(Base):
    """Area of responsibility. Replaces the old fixed category taxonomy.
    Admin manages areas; the demand form picks one; agents are linked to areas."""

    __tablename__ = "areas"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    name = Column(String, nullable=False, unique=True, index=True)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class AreaMembers(Base):
    """N:N link between agents and areas. A new demand in an area becomes a
    task for every agent linked to that area."""

    __tablename__ = "area_members"
    __table_args__ = (
        UniqueConstraint("area_id", "agent_id", name="uq_area_member"),
        {"extend_existing": True},
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    area_id = Column(Integer, nullable=False, index=True)
    agent_id = Column(Integer, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)
