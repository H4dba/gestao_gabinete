from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Integer, String

from core.database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class Agents(Base):
    __tablename__ = "agents"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    name = Column(String, nullable=False)
    username = Column(String, nullable=False, index=True)
    # Plaintext 4-digit PIN kept ONLY so the admin panel can display it (spec requirement).
    # Never returned to non-admin users. Authentication uses password_hash.
    pin = Column(String, nullable=True)
    password_hash = Column(String, nullable=True)
    role = Column(String, nullable=False, default="agent")
    # E-mail notifications. notify_all = receives every movement in the system
    # (new demand, status change, feedback, attachment), not just their own.
    email = Column(String, nullable=True)
    notify_all = Column(Boolean, nullable=False, default=False, server_default="false")
    # Brute-force lockout
    failed_attempts = Column(Integer, nullable=False, default=0)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)
