import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from dependencies.session_auth import get_current_agent, require_admin
from models.agents import Agents
from models.areas import AreaMembers, Areas
from models.demands import Demands

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["areas"])


class AreaCreate(BaseModel):
    name: str
    active: Optional[bool] = True


class AreaUpdate(BaseModel):
    name: Optional[str] = None
    active: Optional[bool] = None


class MemberRequest(BaseModel):
    agent_id: int


@router.get("/areas")
async def list_areas(
    include_inactive: bool = False,
    _agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """List areas (any authenticated user). Used for the demand form and filters."""
    query = select(Areas)
    if not include_inactive:
        query = query.where(Areas.active.is_(True))
    query = query.order_by(Areas.name)
    result = await db.execute(query)
    return {
        "items": [
            {"id": a.id, "name": a.name, "active": a.active}
            for a in result.scalars().all()
        ]
    }


@router.get("/admin/areas")
async def admin_list_areas(
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """List all areas with member and demand counts (admin)."""
    result = await db.execute(select(Areas).order_by(Areas.name))
    areas = result.scalars().all()

    member_rows = await db.execute(
        select(AreaMembers.area_id, func.count(AreaMembers.id)).group_by(AreaMembers.area_id)
    )
    member_counts = {row[0]: row[1] for row in member_rows.all()}

    demand_rows = await db.execute(
        select(Demands.area_id, func.count(Demands.id)).group_by(Demands.area_id)
    )
    demand_counts = {row[0]: row[1] for row in demand_rows.all()}

    return {
        "items": [
            {
                "id": a.id,
                "name": a.name,
                "active": a.active,
                "member_count": member_counts.get(a.id, 0),
                "demand_count": demand_counts.get(a.id, 0),
            }
            for a in areas
        ]
    }


@router.post("/admin/areas")
async def create_area(
    data: AreaCreate,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    name = (data.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Nome da área é obrigatório")

    existing = await db.execute(select(Areas).where(func.lower(Areas.name) == name.lower()))
    if existing.scalars().first():
        raise HTTPException(status_code=400, detail="Já existe uma área com esse nome")

    area = Areas(name=name, active=data.active if data.active is not None else True)
    db.add(area)
    await db.commit()
    await db.refresh(area)
    return {"id": area.id, "name": area.name, "active": area.active}


@router.put("/admin/areas/{area_id}")
async def update_area(
    area_id: int,
    data: AreaUpdate,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Areas).where(Areas.id == area_id))
    area = result.scalars().first()
    if not area:
        raise HTTPException(status_code=404, detail="Área não encontrada")

    if data.name is not None:
        new_name = data.name.strip()
        if not new_name:
            raise HTTPException(status_code=400, detail="Nome da área é obrigatório")
        dup = await db.execute(
            select(Areas).where(func.lower(Areas.name) == new_name.lower(), Areas.id != area_id)
        )
        if dup.scalars().first():
            raise HTTPException(status_code=400, detail="Já existe uma área com esse nome")
        area.name = new_name
    if data.active is not None:
        area.active = data.active

    await db.commit()
    await db.refresh(area)
    return {"id": area.id, "name": area.name, "active": area.active}


@router.delete("/admin/areas/{area_id}")
async def delete_area(
    area_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Areas).where(Areas.id == area_id))
    area = result.scalars().first()
    if not area:
        raise HTTPException(status_code=404, detail="Área não encontrada")

    # Remove membership links; existing demands keep their area_name snapshot.
    await db.execute(delete(AreaMembers).where(AreaMembers.area_id == area_id))
    await db.delete(area)
    await db.commit()
    return {"message": "Área excluída com sucesso"}


@router.get("/admin/areas/{area_id}/members")
async def list_area_members(
    area_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Agents.id, Agents.name, Agents.username)
        .join(AreaMembers, AreaMembers.agent_id == Agents.id)
        .where(AreaMembers.area_id == area_id)
        .order_by(Agents.name)
    )
    return {"items": [{"id": r[0], "name": r[1], "username": r[2]} for r in result.all()]}


@router.post("/admin/areas/{area_id}/members")
async def add_area_member(
    area_id: int,
    data: MemberRequest,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    area = (await db.execute(select(Areas).where(Areas.id == area_id))).scalars().first()
    if not area:
        raise HTTPException(status_code=404, detail="Área não encontrada")
    agent = (await db.execute(select(Agents).where(Agents.id == data.agent_id))).scalars().first()
    if not agent or agent.role != "agent":
        raise HTTPException(status_code=404, detail="Agente não encontrado")

    existing = await db.execute(
        select(AreaMembers).where(
            AreaMembers.area_id == area_id, AreaMembers.agent_id == data.agent_id
        )
    )
    if not existing.scalars().first():
        db.add(AreaMembers(area_id=area_id, agent_id=data.agent_id))
        await db.commit()
    return {"message": "Agente vinculado à área"}


@router.delete("/admin/areas/{area_id}/members/{agent_id}")
async def remove_area_member(
    area_id: int,
    agent_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(
        delete(AreaMembers).where(
            AreaMembers.area_id == area_id, AreaMembers.agent_id == agent_id
        )
    )
    await db.commit()
    return {"message": "Agente desvinculado da área"}
