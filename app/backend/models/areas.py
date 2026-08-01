from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Integer, String, UniqueConstraint

from core.database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class Areas(Base):
    """Category (first level of the taxonomy). Shown in the UI as "Categoria".
    Admin manages them; the demand form picks one; agents linked to a category
    are responsible for every demand in it."""

    __tablename__ = "areas"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    name = Column(String, nullable=False, unique=True, index=True)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class AreaMembers(Base):
    """N:N link between agents and categories. A new demand in a category becomes
    a task for every agent linked to that category."""

    __tablename__ = "area_members"
    __table_args__ = (
        UniqueConstraint("area_id", "agent_id", name="uq_area_member"),
        {"extend_existing": True},
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    area_id = Column(Integer, nullable=False, index=True)
    agent_id = Column(Integer, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)


class Subareas(Base):
    """Subcategory (second level). Always belongs to one category (area_id)."""

    __tablename__ = "subareas"
    __table_args__ = (
        UniqueConstraint("area_id", "name", name="uq_subarea_name"),
        {"extend_existing": True},
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    area_id = Column(Integer, nullable=False, index=True)
    name = Column(String, nullable=False)
    active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class SubareaMembers(Base):
    """N:N link between agents and subcategories, for responsibility defined at
    the finer level (e.g. "Consulta / exame" but not the whole "Saúde")."""

    __tablename__ = "subarea_members"
    __table_args__ = (
        UniqueConstraint("subarea_id", "agent_id", name="uq_subarea_member"),
        {"extend_existing": True},
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    subarea_id = Column(Integer, nullable=False, index=True)
    agent_id = Column(Integer, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)
