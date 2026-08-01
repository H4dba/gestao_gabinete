"""Shared helpers for serializing demands, resolving responsibles and computing
unread markers."""
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Optional, Set, Tuple

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.areas import AreaMembers, SubareaMembers
from models.demands import Demands
from models.history import DemandAssignees, DemandReads, Feedbacks


def _iso(dt):
    return dt.isoformat() if dt else None


def serialize_demand(d: Demands) -> Dict:
    return {
        "id": d.id,
        "agent_id": d.agent_id,
        "agent_name": d.agent_name,
        "requester_name": d.requester_name,
        "requester_birthdate": d.requester_birthdate,
        "requester_phone": d.requester_phone,
        "has_whatsapp": d.has_whatsapp,
        "accepts_updates": d.accepts_updates,
        "address": d.address,
        "neighborhood": d.neighborhood,
        "district": d.district,
        "reference_point": d.reference_point,
        "demand_same_address": d.demand_same_address,
        "demand_address": d.demand_address,
        "demand_neighborhood": d.demand_neighborhood,
        "demand_district": d.demand_district,
        "demand_reference_point": d.demand_reference_point,
        "description": d.description,
        "area_id": d.area_id,
        "area_name": d.area_name,
        "subarea_id": d.subarea_id,
        "subarea_name": d.subarea_name,
        "cep": d.cep,
        "demand_cep": d.demand_cep,
        "photo_keys": d.photo_keys,
        "is_at_location": d.is_at_location,
        "latitude": d.latitude,
        "longitude": d.longitude,
        "status": d.status,
        "created_at": _iso(d.created_at),
        "updated_at": _iso(d.updated_at),
    }


def _aware(dt):
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


# ---------- Responsibility ----------
# An agent is responsible for a demand when any of these hold:
#   * they are linked to the demand's category (area_members)
#   * they are linked to the demand's subcategory (subarea_members)
#   * the admin assigned the demand to them manually (demand_assignees)


async def agent_scope(db: AsyncSession, agent_id: int) -> Tuple[List[int], List[int], List[int]]:
    """Return (category ids, subcategory ids, manually assigned demand ids)."""
    area_rows = await db.execute(
        select(AreaMembers.area_id).where(AreaMembers.agent_id == agent_id)
    )
    subarea_rows = await db.execute(
        select(SubareaMembers.subarea_id).where(SubareaMembers.agent_id == agent_id)
    )
    assigned_rows = await db.execute(
        select(DemandAssignees.demand_id).where(DemandAssignees.agent_id == agent_id)
    )
    return (
        [r[0] for r in area_rows.all()],
        [r[0] for r in subarea_rows.all()],
        [r[0] for r in assigned_rows.all()],
    )


def responsible_clause(area_ids: List[int], subarea_ids: List[int], demand_ids: List[int]):
    """OR-clause matching the demands the given scope is responsible for.
    Returns None when the scope is empty (i.e. matches nothing)."""
    clauses = []
    if area_ids:
        clauses.append(Demands.area_id.in_(area_ids))
    if subarea_ids:
        clauses.append(Demands.subarea_id.in_(subarea_ids))
    if demand_ids:
        clauses.append(Demands.id.in_(demand_ids))
    if not clauses:
        return None
    return or_(*clauses)


async def is_responsible(db: AsyncSession, agent_id: int, demand: Demands) -> bool:
    """Whether this agent is responsible for this specific demand."""
    area_ids, subarea_ids, assigned_ids = await agent_scope(db, agent_id)
    if demand.area_id is not None and demand.area_id in area_ids:
        return True
    if demand.subarea_id is not None and demand.subarea_id in subarea_ids:
        return True
    return demand.id in assigned_ids


async def responsible_agent_ids(db: AsyncSession, demand: Demands) -> Set[int]:
    """All agents responsible for a demand, from every source."""
    ids: Set[int] = set()
    if demand.area_id is not None:
        rows = await db.execute(
            select(AreaMembers.agent_id).where(AreaMembers.area_id == demand.area_id)
        )
        ids.update(r[0] for r in rows.all())
    if demand.subarea_id is not None:
        rows = await db.execute(
            select(SubareaMembers.agent_id).where(SubareaMembers.subarea_id == demand.subarea_id)
        )
        ids.update(r[0] for r in rows.all())
    rows = await db.execute(
        select(DemandAssignees.agent_id).where(DemandAssignees.demand_id == demand.id)
    )
    ids.update(r[0] for r in rows.all())
    return ids


async def compute_new_ids(db: AsyncSession, agent_id: int, demands: Iterable[Demands]) -> Set[int]:
    """Return the set of demand ids that have unseen updates for this agent."""
    demand_ids = [d.id for d in demands]
    if not demand_ids:
        return set()

    # Latest feedback time per demand
    fb_rows = await db.execute(
        select(Feedbacks.demand_id, func.max(Feedbacks.created_at))
        .where(Feedbacks.demand_id.in_(demand_ids))
        .group_by(Feedbacks.demand_id)
    )
    latest_feedback = {row[0]: _aware(row[1]) for row in fb_rows.all()}

    # This agent's read markers
    read_rows = await db.execute(
        select(DemandReads).where(
            DemandReads.agent_id == agent_id, DemandReads.demand_id.in_(demand_ids)
        )
    )
    reads = {r.demand_id: r for r in read_rows.scalars().all()}

    new_ids: Set[int] = set()
    for d in demands:
        r = reads.get(d.id)
        if r is None:
            new_ids.add(d.id)
            continue
        if r.last_seen_status != d.status:
            new_ids.add(d.id)
            continue
        fb_at = latest_feedback.get(d.id)
        if fb_at is not None:
            seen_at = _aware(r.last_seen_feedback_at)
            if seen_at is None or fb_at > seen_at:
                new_ids.add(d.id)
    return new_ids


async def mark_read(db: AsyncSession, agent_id: int, demand: Demands) -> None:
    """Record that this agent has seen the current state of the demand."""
    fb_row = await db.execute(
        select(func.max(Feedbacks.created_at)).where(Feedbacks.demand_id == demand.id)
    )
    latest_fb = fb_row.scalar()

    existing = await db.execute(
        select(DemandReads).where(
            DemandReads.agent_id == agent_id, DemandReads.demand_id == demand.id
        )
    )
    r = existing.scalars().first()
    if r is None:
        r = DemandReads(agent_id=agent_id, demand_id=demand.id)
        db.add(r)
    r.last_seen_status = demand.status
    r.last_seen_feedback_at = latest_fb or datetime.now(timezone.utc)
    await db.commit()


def status_counters(demands: List[Demands]) -> Dict[str, int]:
    """Pending / in-progress / concluded counters for a task list."""
    pendentes = 0
    em_andamento = 0
    concluidas = 0
    for d in demands:
        if d.status in ("enviada", "recebida"):
            pendentes += 1
        elif d.status == "em_andamento":
            em_andamento += 1
        elif d.status == "concluida":
            concluidas += 1
    return {"pendentes": pendentes, "em_andamento": em_andamento, "concluidas": concluidas}
