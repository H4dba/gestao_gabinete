import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.security import STATUS_ENVIADA
from dependencies.session_auth import get_current_agent
from models.agents import Agents
from models.areas import AreaMembers, Areas
from models.demands import Demands
from models.history import Feedbacks, StatusHistory
from services.demand_helpers import compute_new_ids, mark_read, serialize_demand

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/demands", tags=["demands"])


class CreateDemandRequest(BaseModel):
    requester_name: str
    requester_birthdate: Optional[str] = None
    requester_phone: str
    has_whatsapp: Optional[bool] = False
    accepts_updates: Optional[bool] = False
    address: str
    neighborhood: Optional[str] = None
    district: Optional[str] = None
    reference_point: Optional[str] = None
    demand_same_address: Optional[bool] = True
    demand_address: Optional[str] = None
    demand_neighborhood: Optional[str] = None
    demand_district: Optional[str] = None
    demand_reference_point: Optional[str] = None
    description: str
    area_id: int
    photo_keys: Optional[str] = None
    is_at_location: Optional[bool] = False
    latitude: Optional[float] = None
    longitude: Optional[float] = None


async def _can_view(agent: Agents, demand: Demands, db: AsyncSession) -> bool:
    if agent.role == "admin":
        return True
    if demand.agent_id == agent.id:
        return True
    # area member of the demand's area
    if demand.area_id is not None:
        result = await db.execute(
            select(AreaMembers).where(
                AreaMembers.area_id == demand.area_id, AreaMembers.agent_id == agent.id
            )
        )
        if result.scalars().first():
            return True
    return False


@router.get("/my")
async def get_my_demands(
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Demands created by the current agent (tab 'Minhas Demandas')."""
    result = await db.execute(
        select(Demands).where(Demands.agent_id == agent.id).order_by(Demands.created_at.desc())
    )
    items = result.scalars().all()
    new_ids = await compute_new_ids(db, agent.id, items)
    return {
        "items": [{**serialize_demand(d), "is_new": d.id in new_ids} for d in items],
        "total": len(items),
    }


@router.post("/create")
async def create_demand(
    data: CreateDemandRequest,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Create a new demand. Status starts as 'enviada'."""
    if agent.role not in ("agent", "admin"):
        raise HTTPException(status_code=403, detail="Sem permissão para criar demandas")

    area = (await db.execute(select(Areas).where(Areas.id == data.area_id))).scalars().first()
    if not area:
        raise HTTPException(status_code=400, detail="Área inválida")

    new_demand = Demands(
        agent_id=agent.id,
        agent_name=agent.name,
        requester_name=data.requester_name,
        requester_birthdate=data.requester_birthdate or "",
        requester_phone=data.requester_phone,
        has_whatsapp=data.has_whatsapp or False,
        accepts_updates=data.accepts_updates or False,
        address=data.address,
        neighborhood=data.neighborhood or "",
        district=data.district or "",
        reference_point=data.reference_point or "",
        demand_same_address=data.demand_same_address if data.demand_same_address is not None else True,
        demand_address=data.demand_address or "",
        demand_neighborhood=data.demand_neighborhood or "",
        demand_district=data.demand_district or "",
        demand_reference_point=data.demand_reference_point or "",
        description=data.description,
        area_id=area.id,
        area_name=area.name,
        photo_keys=data.photo_keys or "[]",
        is_at_location=data.is_at_location or False,
        latitude=data.latitude,
        longitude=data.longitude,
        status=STATUS_ENVIADA,
    )
    db.add(new_demand)
    await db.commit()
    await db.refresh(new_demand)

    db.add(StatusHistory(demand_id=new_demand.id, from_status=None, to_status=STATUS_ENVIADA, changed_by=agent.name))
    await db.commit()

    return {
        "id": new_demand.id,
        "agent_name": new_demand.agent_name,
        "requester_name": new_demand.requester_name,
        "area_name": new_demand.area_name,
        "status": new_demand.status,
        "message": "Demanda cadastrada com sucesso",
    }


@router.get("/{demand_id}")
async def get_demand(
    demand_id: int,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Demands).where(Demands.id == demand_id))
    demand = result.scalars().first()
    if not demand:
        raise HTTPException(status_code=404, detail="Demanda não encontrada")
    if not await _can_view(agent, demand, db):
        raise HTTPException(status_code=403, detail="Sem permissão para ver esta demanda")
    return serialize_demand(demand)


@router.get("/{demand_id}/history")
async def get_demand_history(
    demand_id: int,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Demands).where(Demands.id == demand_id))
    demand = result.scalars().first()
    if not demand:
        raise HTTPException(status_code=404, detail="Demanda não encontrada")
    if not await _can_view(agent, demand, db):
        raise HTTPException(status_code=403, detail="Sem permissão")

    sh = await db.execute(
        select(StatusHistory).where(StatusHistory.demand_id == demand_id).order_by(StatusHistory.created_at)
    )
    fb = await db.execute(
        select(Feedbacks).where(Feedbacks.demand_id == demand_id).order_by(Feedbacks.created_at)
    )
    return {
        "status_history": [
            {
                "from_status": h.from_status,
                "to_status": h.to_status,
                "changed_by": h.changed_by,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in sh.scalars().all()
        ],
        "feedbacks": [
            {
                "author": f.author,
                "message": f.message,
                "created_at": f.created_at.isoformat() if f.created_at else None,
            }
            for f in fb.scalars().all()
        ],
    }


@router.post("/{demand_id}/read")
async def mark_demand_read(
    demand_id: int,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Demands).where(Demands.id == demand_id))
    demand = result.scalars().first()
    if not demand:
        raise HTTPException(status_code=404, detail="Demanda não encontrada")
    if not await _can_view(agent, demand, db):
        raise HTTPException(status_code=403, detail="Sem permissão")
    await mark_read(db, agent.id, demand)
    return {"message": "ok"}
