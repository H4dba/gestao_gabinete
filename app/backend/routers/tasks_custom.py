import logging

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from dependencies.session_auth import get_current_agent
from models.agents import Agents
from models.demands import Demands
from services.demand_helpers import (
    agent_scope,
    compute_new_ids,
    responsible_clause,
    serialize_demand,
    status_counters,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


@router.get("/my")
async def get_my_tasks(
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Demands the current agent is responsible for — by category, by
    subcategory or by manual assignment (tab 'Minhas Tarefas')."""
    area_ids, subarea_ids, assigned_ids = await agent_scope(db, agent.id)
    clause = responsible_clause(area_ids, subarea_ids, assigned_ids)

    if clause is None:
        return {
            "items": [],
            "total": 0,
            "counters": {"pendentes": 0, "em_andamento": 0, "concluidas": 0},
        }

    result = await db.execute(
        select(Demands).where(clause).order_by(Demands.created_at.desc())
    )
    items = result.scalars().all()
    new_ids = await compute_new_ids(db, agent.id, items)

    return {
        "items": [{**serialize_demand(d), "is_new": d.id in new_ids} for d in items],
        "total": len(items),
        "counters": status_counters(items),
    }
