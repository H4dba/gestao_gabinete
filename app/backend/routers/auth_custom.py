import logging
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.security import (
    LOCKOUT_MINUTES,
    MAX_FAILED_ATTEMPTS,
    SESSION_TTL_DAYS,
    generate_token,
    verify_password,
)
from dependencies.session_auth import get_current_agent
from models.agents import Agents
from models.areas import AreaMembers, Areas, SubareaMembers, Subareas
from models.sessions import Sessions

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


class AreaInfo(BaseModel):
    id: int
    name: str


class LoginResponse(BaseModel):
    id: int
    name: str
    username: str
    role: str
    token: str
    areas: List[AreaInfo] = []
    subareas: List[AreaInfo] = []


async def _agent_areas(agent_id: int, db: AsyncSession) -> List[AreaInfo]:
    """Categories this user is responsible for."""
    result = await db.execute(
        select(Areas.id, Areas.name)
        .join(AreaMembers, AreaMembers.area_id == Areas.id)
        .where(AreaMembers.agent_id == agent_id)
        .order_by(Areas.name)
    )
    return [AreaInfo(id=row[0], name=row[1]) for row in result.all()]


async def _agent_subareas(agent_id: int, db: AsyncSession) -> List[AreaInfo]:
    """Subcategories this user is responsible for, labelled "Categoria › Sub"."""
    result = await db.execute(
        select(Subareas.id, Subareas.name, Areas.name)
        .join(SubareaMembers, SubareaMembers.subarea_id == Subareas.id)
        .join(Areas, Areas.id == Subareas.area_id)
        .where(SubareaMembers.agent_id == agent_id)
        .order_by(Areas.name, Subareas.name)
    )
    return [AreaInfo(id=row[0], name=f"{row[2]} › {row[1]}") for row in result.all()]


def _aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


@router.post("/login", response_model=LoginResponse)
async def login(data: LoginRequest, db: AsyncSession = Depends(get_db)):
    # Case-insensitive so "Adriana.Costa" and "adriana.costa" both work.
    username = (data.username or "").strip()
    result = await db.execute(
        select(Agents).where(func.lower(Agents.username) == username.lower())
    )
    agent = result.scalars().first()

    if not agent:
        # Avoid leaking which usernames exist
        raise HTTPException(status_code=401, detail="Usuário ou senha inválidos")

    now = datetime.now(timezone.utc)
    locked_until = _aware(agent.locked_until)
    if locked_until and locked_until > now:
        remaining = int((locked_until - now).total_seconds() // 60) + 1
        raise HTTPException(
            status_code=423,
            detail=f"Acesso bloqueado por excesso de tentativas. Tente novamente em {remaining} min.",
        )

    if not verify_password(data.password, agent.password_hash):
        agent.failed_attempts = (agent.failed_attempts or 0) + 1
        if agent.failed_attempts >= MAX_FAILED_ATTEMPTS:
            agent.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
            agent.failed_attempts = 0
            await db.commit()
            raise HTTPException(
                status_code=423,
                detail=f"Muitas tentativas. Acesso bloqueado por {LOCKOUT_MINUTES} minutos.",
            )
        await db.commit()
        raise HTTPException(status_code=401, detail="Usuário ou senha inválidos")

    # Success — reset counters and issue a session
    agent.failed_attempts = 0
    agent.locked_until = None

    token = generate_token()
    session = Sessions(
        token=token,
        agent_id=agent.id,
        expires_at=now + timedelta(days=SESSION_TTL_DAYS),
    )
    db.add(session)
    await db.commit()

    return LoginResponse(
        id=agent.id,
        name=agent.name,
        username=agent.username,
        role=agent.role,
        token=token,
        areas=await _agent_areas(agent.id, db),
        subareas=await _agent_subareas(agent.id, db),
    )


@router.get("/me")
async def get_me(agent: Agents = Depends(get_current_agent), db: AsyncSession = Depends(get_db)):
    areas = await _agent_areas(agent.id, db)
    subareas = await _agent_subareas(agent.id, db)
    return {
        "id": agent.id,
        "name": agent.name,
        "username": agent.username,
        "role": agent.role,
        "areas": [a.model_dump() for a in areas],
        "subareas": [s.model_dump() for s in subareas],
    }


@router.post("/logout")
async def logout(agent: Agents = Depends(get_current_agent), db: AsyncSession = Depends(get_db)):
    # Delete all sessions for this agent (simple logout-everywhere)
    result = await db.execute(select(Sessions).where(Sessions.agent_id == agent.id))
    for s in result.scalars().all():
        await db.delete(s)
    await db.commit()
    return {"message": "Sessão encerrada"}
