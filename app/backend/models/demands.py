from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Float, Integer, String

from core.database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class Demands(Base):
    __tablename__ = "demands"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)

    # Author (agent who created the demand). Linked by id; name kept as a snapshot
    # for the immutable signature and Excel export.
    agent_id = Column(Integer, nullable=False, index=True)
    agent_name = Column(String, nullable=False)

    # Requester data
    requester_name = Column(String, nullable=False)
    requester_birthdate = Column(String, nullable=True)
    requester_phone = Column(String, nullable=False)
    has_whatsapp = Column(Boolean, nullable=True)
    accepts_updates = Column(Boolean, nullable=True)
    cep = Column(String, nullable=True)
    address = Column(String, nullable=False)
    neighborhood = Column(String, nullable=True)
    district = Column(String, nullable=True)
    reference_point = Column(String, nullable=True)

    # Demand location
    demand_same_address = Column(Boolean, nullable=True)
    demand_cep = Column(String, nullable=True)
    demand_address = Column(String, nullable=True)
    demand_neighborhood = Column(String, nullable=True)
    demand_district = Column(String, nullable=True)
    demand_reference_point = Column(String, nullable=True)

    # Content
    description = Column(String, nullable=False)
    # Taxonomy: area_id = category, subarea_id = subcategory. Names are snapshots
    # so the demand keeps its label even if the taxonomy is renamed or deleted.
    area_id = Column(Integer, nullable=True, index=True)
    area_name = Column(String, nullable=True)
    subarea_id = Column(Integer, nullable=True, index=True)
    subarea_name = Column(String, nullable=True)
    photo_keys = Column(String, nullable=True)  # JSON array of file keys
    is_at_location = Column(Boolean, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    # Lifecycle
    status = Column(String, nullable=False, default="enviada")
    created_at = Column(DateTime(timezone=True), default=_utcnow)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)
