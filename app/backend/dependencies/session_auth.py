"""Session-based authentication dependencies.

The frontend sends the session token as an `Authorization: Bearer <token>`
header. We look it up in the `sessions` table to find the agent.
"""
import logging
from datetime import datetime, timezone
from typing import Optional

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from models.agents import Agents
from models.sessions import Sessions

logger = logging.getLogger(__name__)


def _extract_token(authorization: Optional[str]) -> str:
    if not authorization:
        return ""
    parts = authorization.split(" ", 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return authorization.strip()


async def get_current_agent(
    authorization: Optional[str] = Header(None),
    db: AsyncSession = Depends(get_db),
) -> Agents:
    token = _extract_token(authorization)
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Não autenticado")

    result = await db.execute(select(Sessions).where(Sessions.token == token))
    session = result.scalars().first()
    if not session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão inválida")

    expires_at = session.expires_at
    if expires_at is not None:
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if expires_at < datetime.now(timezone.utc):
            await db.delete(session)
            await db.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão expirada")

    agent_result = await db.execute(select(Agents).where(Agents.id == session.agent_id))
    agent = agent_result.scalars().first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sessão inválida")
    return agent


async def require_admin(agent: Agents = Depends(get_current_agent)) -> Agents:
    if agent.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Acesso de administrador necessário")
    return agent
