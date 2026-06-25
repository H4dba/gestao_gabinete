from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Integer, String

from core.database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class Sessions(Base):
    """Server-side login sessions. The token is sent by the client as a
    Bearer token and looked up here to identify the agent."""

    __tablename__ = "sessions"
    __table_args__ = {"extend_existing": True}

    id = Column(Integer, primary_key=True, index=True, autoincrement=True, nullable=False)
    token = Column(String, nullable=False, unique=True, index=True)
    agent_id = Column(Integer, nullable=False, index=True)
    created_at = Column(DateTime(timezone=True), default=_utcnow)
    expires_at = Column(DateTime(timezone=True), nullable=False)
