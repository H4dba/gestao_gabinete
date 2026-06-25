"""Shared helpers for serializing demands and computing unread markers."""
from datetime import datetime, timezone
from typing import Dict, Iterable, List, Set

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from models.demands import Demands
from models.history import DemandReads, Feedbacks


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
