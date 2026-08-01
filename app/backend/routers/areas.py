import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from dependencies.session_auth import get_current_agent, require_admin
from models.agents import Agents
from models.areas import AreaMembers, Areas, SubareaMembers, Subareas
from models.demands import Demands

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["areas"])


class AreaCreate(BaseModel):
    name: str
    active: Optional[bool] = True


class AreaUpdate(BaseModel):
    name: Optional[str] = None
    active: Optional[bool] = None


class SubareaCreate(BaseModel):
    name: str
    active: Optional[bool] = True


class SubareaUpdate(BaseModel):
    name: Optional[str] = None
    active: Optional[bool] = None


class MemberRequest(BaseModel):
    agent_id: int


async def _get_area_or_404(area_id: int, db: AsyncSession) -> Areas:
    area = (await db.execute(select(Areas).where(Areas.id == area_id))).scalars().first()
    if not area:
        raise HTTPException(status_code=404, detail="Categoria não encontrada")
    return area


async def _get_subarea_or_404(subarea_id: int, db: AsyncSession) -> Subareas:
    sub = (await db.execute(select(Subareas).where(Subareas.id == subarea_id))).scalars().first()
    if not sub:
        raise HTTPException(status_code=404, detail="Subcategoria não encontrada")
    return sub


async def _get_agent_or_404(agent_id: int, db: AsyncSession) -> Agents:
    agent = (await db.execute(select(Agents).where(Agents.id == agent_id))).scalars().first()
    if not agent or agent.role != "agent":
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    return agent


@router.get("/areas")
async def list_areas(
    include_inactive: bool = False,
    _agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Categories with their subcategories nested (any authenticated user).
    Used by the demand form and by the admin filters."""
    query = select(Areas)
    if not include_inactive:
        query = query.where(Areas.active.is_(True))
    areas = (await db.execute(query.order_by(Areas.name))).scalars().all()

    sub_query = select(Subareas)
    if not include_inactive:
        sub_query = sub_query.where(Subareas.active.is_(True))
    subareas = (await db.execute(sub_query.order_by(Subareas.name))).scalars().all()

    by_area = {}
    for s in subareas:
        by_area.setdefault(s.area_id, []).append(
            {"id": s.id, "area_id": s.area_id, "name": s.name, "active": s.active}
        )

    return {
        "items": [
            {
                "id": a.id,
                "name": a.name,
                "active": a.active,
                "subareas": by_area.get(a.id, []),
            }
            for a in areas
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

    subareas = (await db.execute(select(Subareas).order_by(Subareas.name))).scalars().all()

    sub_member_rows = await db.execute(
        select(SubareaMembers.subarea_id, func.count(SubareaMembers.id)).group_by(
            SubareaMembers.subarea_id
        )
    )
    sub_member_counts = {row[0]: row[1] for row in sub_member_rows.all()}

    sub_demand_rows = await db.execute(
        select(Demands.subarea_id, func.count(Demands.id)).group_by(Demands.subarea_id)
    )
    sub_demand_counts = {row[0]: row[1] for row in sub_demand_rows.all()}

    subs_by_area = {}
    for s in subareas:
        subs_by_area.setdefault(s.area_id, []).append(
            {
                "id": s.id,
                "area_id": s.area_id,
                "name": s.name,
                "active": s.active,
                "member_count": sub_member_counts.get(s.id, 0),
                "demand_count": sub_demand_counts.get(s.id, 0),
            }
        )

    return {
        "items": [
            {
                "id": a.id,
                "name": a.name,
                "active": a.active,
                "member_count": member_counts.get(a.id, 0),
                "demand_count": demand_counts.get(a.id, 0),
                "subareas": subs_by_area.get(a.id, []),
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
        raise HTTPException(status_code=400, detail="Nome da categoria é obrigatório")

    existing = await db.execute(select(Areas).where(func.lower(Areas.name) == name.lower()))
    if existing.scalars().first():
        raise HTTPException(status_code=400, detail="Já existe uma categoria com esse nome")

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
    area = await _get_area_or_404(area_id, db)

    if data.name is not None:
        new_name = data.name.strip()
        if not new_name:
            raise HTTPException(status_code=400, detail="Nome da categoria é obrigatório")
        dup = await db.execute(
            select(Areas).where(func.lower(Areas.name) == new_name.lower(), Areas.id != area_id)
        )
        if dup.scalars().first():
            raise HTTPException(status_code=400, detail="Já existe uma categoria com esse nome")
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
    area = await _get_area_or_404(area_id, db)

    # Remove memberships and subcategories; existing demands keep their
    # area_name/subarea_name snapshots.
    sub_ids = [
        r[0] for r in (await db.execute(select(Subareas.id).where(Subareas.area_id == area_id))).all()
    ]
    if sub_ids:
        await db.execute(delete(SubareaMembers).where(SubareaMembers.subarea_id.in_(sub_ids)))
        await db.execute(delete(Subareas).where(Subareas.id.in_(sub_ids)))
    await db.execute(delete(AreaMembers).where(AreaMembers.area_id == area_id))
    await db.delete(area)
    await db.commit()
    return {"message": "Categoria excluída com sucesso"}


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
    await _get_area_or_404(area_id, db)
    await _get_agent_or_404(data.agent_id, db)

    existing = await db.execute(
        select(AreaMembers).where(
            AreaMembers.area_id == area_id, AreaMembers.agent_id == data.agent_id
        )
    )
    if not existing.scalars().first():
        db.add(AreaMembers(area_id=area_id, agent_id=data.agent_id))
        await db.commit()
    return {"message": "Usuário vinculado à categoria"}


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
    return {"message": "Usuário desvinculado da categoria"}


# ---------- Subcategories ----------
@router.get("/admin/areas/{area_id}/subareas")
async def list_subareas(
    area_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    await _get_area_or_404(area_id, db)
    result = await db.execute(
        select(Subareas).where(Subareas.area_id == area_id).order_by(Subareas.name)
    )
    return {
        "items": [
            {"id": s.id, "area_id": s.area_id, "name": s.name, "active": s.active}
            for s in result.scalars().all()
        ]
    }


@router.post("/admin/areas/{area_id}/subareas")
async def create_subarea(
    area_id: int,
    data: SubareaCreate,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    await _get_area_or_404(area_id, db)
    name = (data.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Nome da subcategoria é obrigatório")

    existing = await db.execute(
        select(Subareas).where(
            Subareas.area_id == area_id, func.lower(Subareas.name) == name.lower()
        )
    )
    if existing.scalars().first():
        raise HTTPException(
            status_code=400, detail="Já existe uma subcategoria com esse nome nesta categoria"
        )

    sub = Subareas(area_id=area_id, name=name, active=data.active if data.active is not None else True)
    db.add(sub)
    await db.commit()
    await db.refresh(sub)
    return {"id": sub.id, "area_id": sub.area_id, "name": sub.name, "active": sub.active}


@router.put("/admin/subareas/{subarea_id}")
async def update_subarea(
    subarea_id: int,
    data: SubareaUpdate,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    sub = await _get_subarea_or_404(subarea_id, db)

    if data.name is not None:
        new_name = data.name.strip()
        if not new_name:
            raise HTTPException(status_code=400, detail="Nome da subcategoria é obrigatório")
        dup = await db.execute(
            select(Subareas).where(
                Subareas.area_id == sub.area_id,
                func.lower(Subareas.name) == new_name.lower(),
                Subareas.id != subarea_id,
            )
        )
        if dup.scalars().first():
            raise HTTPException(
                status_code=400, detail="Já existe uma subcategoria com esse nome nesta categoria"
            )
        sub.name = new_name
    if data.active is not None:
        sub.active = data.active

    await db.commit()
    await db.refresh(sub)
    return {"id": sub.id, "area_id": sub.area_id, "name": sub.name, "active": sub.active}


@router.delete("/admin/subareas/{subarea_id}")
async def delete_subarea(
    subarea_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    sub = await _get_subarea_or_404(subarea_id, db)
    # Demands keep their subarea_name snapshot.
    await db.execute(delete(SubareaMembers).where(SubareaMembers.subarea_id == subarea_id))
    await db.delete(sub)
    await db.commit()
    return {"message": "Subcategoria excluída com sucesso"}


@router.get("/admin/subareas/{subarea_id}/members")
async def list_subarea_members(
    subarea_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Agents.id, Agents.name, Agents.username)
        .join(SubareaMembers, SubareaMembers.agent_id == Agents.id)
        .where(SubareaMembers.subarea_id == subarea_id)
        .order_by(Agents.name)
    )
    return {"items": [{"id": r[0], "name": r[1], "username": r[2]} for r in result.all()]}


@router.post("/admin/subareas/{subarea_id}/members")
async def add_subarea_member(
    subarea_id: int,
    data: MemberRequest,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    await _get_subarea_or_404(subarea_id, db)
    await _get_agent_or_404(data.agent_id, db)

    existing = await db.execute(
        select(SubareaMembers).where(
            SubareaMembers.subarea_id == subarea_id, SubareaMembers.agent_id == data.agent_id
        )
    )
    if not existing.scalars().first():
        db.add(SubareaMembers(subarea_id=subarea_id, agent_id=data.agent_id))
        await db.commit()
    return {"message": "Usuário vinculado à subcategoria"}


@router.delete("/admin/subareas/{subarea_id}/members/{agent_id}")
async def remove_subarea_member(
    subarea_id: int,
    agent_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(
        delete(SubareaMembers).where(
            SubareaMembers.subarea_id == subarea_id, SubareaMembers.agent_id == agent_id
        )
    )
    await db.commit()
    return {"message": "Usuário desvinculado da subcategoria"}
