import logging
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.security import STATUS_ENVIADA, STATUS_RECUSADA, VALID_STATUSES
from dependencies.session_auth import get_current_agent
from models.agents import Agents
from models.areas import Areas, Subareas
from models.demands import Demands
from models.history import DemandAttachments, Feedbacks, StatusHistory
from services.demand_helpers import compute_new_ids, is_responsible, mark_read, serialize_demand
from services.notifications import (
    notify_attachment,
    notify_demand_created,
    notify_feedback,
    notify_status_changed,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/demands", tags=["demands"])


class CreateDemandRequest(BaseModel):
    requester_name: str
    requester_birthdate: Optional[str] = None
    requester_phone: str
    has_whatsapp: Optional[bool] = False
    accepts_updates: Optional[bool] = False
    cep: Optional[str] = None
    address: str
    neighborhood: Optional[str] = None
    district: Optional[str] = None
    reference_point: Optional[str] = None
    demand_same_address: Optional[bool] = True
    demand_cep: Optional[str] = None
    demand_address: Optional[str] = None
    demand_neighborhood: Optional[str] = None
    demand_district: Optional[str] = None
    demand_reference_point: Optional[str] = None
    description: str
    area_id: int
    subarea_id: Optional[int] = None
    photo_keys: Optional[str] = None
    is_at_location: Optional[bool] = False
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class UpdateStatusRequest(BaseModel):
    status: Optional[str] = None
    feedback: Optional[str] = None  # appended as a new feedback entry


class AttachmentRequest(BaseModel):
    file_key: str
    filename: Optional[str] = None
    content_type: Optional[str] = None


async def _can_view(agent: Agents, demand: Demands, db: AsyncSession) -> bool:
    if agent.role == "admin":
        return True
    if demand.agent_id == agent.id:
        return True
    return await is_responsible(db, agent.id, demand)


async def _can_edit(agent: Agents, demand: Demands, db: AsyncSession) -> bool:
    """Only the admin and the responsibles (by category, by subcategory or by
    manual assignment) may change status, give feedback or attach files."""
    if agent.role == "admin":
        return True
    return await is_responsible(db, agent.id, demand)


def _serialize_attachment(a: DemandAttachments) -> dict:
    return {
        "id": a.id,
        "file_key": a.file_key,
        "filename": a.filename,
        "content_type": a.content_type,
        "uploaded_by": a.uploaded_by,
        "uploaded_by_id": a.uploaded_by_id,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "url": f"/api/v1/files/{a.file_key}",
    }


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
    background: BackgroundTasks,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Create a new demand. Status starts as 'enviada'."""
    if agent.role not in ("agent", "admin"):
        raise HTTPException(status_code=403, detail="Sem permissão para criar demandas")

    area = (await db.execute(select(Areas).where(Areas.id == data.area_id))).scalars().first()
    if not area:
        raise HTTPException(status_code=400, detail="Categoria inválida")

    subarea = None
    if data.subarea_id is not None:
        subarea = (
            await db.execute(select(Subareas).where(Subareas.id == data.subarea_id))
        ).scalars().first()
        if not subarea or subarea.area_id != area.id:
            raise HTTPException(
                status_code=400, detail="Subcategoria inválida para a categoria escolhida"
            )
    else:
        # If the category has subcategories, choosing one is mandatory.
        has_subs = (
            await db.execute(
                select(Subareas.id).where(Subareas.area_id == area.id, Subareas.active.is_(True)).limit(1)
            )
        ).first()
        if has_subs:
            raise HTTPException(status_code=400, detail="Selecione a subcategoria da demanda")

    new_demand = Demands(
        agent_id=agent.id,
        agent_name=agent.name,
        requester_name=data.requester_name,
        requester_birthdate=data.requester_birthdate or "",
        requester_phone=data.requester_phone,
        has_whatsapp=data.has_whatsapp or False,
        accepts_updates=data.accepts_updates or False,
        cep=data.cep or "",
        address=data.address,
        neighborhood=data.neighborhood or "",
        district=data.district or "",
        reference_point=data.reference_point or "",
        demand_same_address=data.demand_same_address if data.demand_same_address is not None else True,
        demand_cep=data.demand_cep or "",
        demand_address=data.demand_address or "",
        demand_neighborhood=data.demand_neighborhood or "",
        demand_district=data.demand_district or "",
        demand_reference_point=data.demand_reference_point or "",
        description=data.description,
        area_id=area.id,
        area_name=area.name,
        subarea_id=subarea.id if subarea else None,
        subarea_name=subarea.name if subarea else None,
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

    await notify_demand_created(db, background, new_demand, agent)

    return {
        "id": new_demand.id,
        "agent_name": new_demand.agent_name,
        "requester_name": new_demand.requester_name,
        "area_name": new_demand.area_name,
        "subarea_name": new_demand.subarea_name,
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
    return {**serialize_demand(demand), "can_edit": await _can_edit(agent, demand, db)}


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
    att = await db.execute(
        select(DemandAttachments)
        .where(DemandAttachments.demand_id == demand_id)
        .order_by(DemandAttachments.created_at)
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
        "attachments": [_serialize_attachment(a) for a in att.scalars().all()],
    }


@router.put("/{demand_id}/status")
async def update_demand_status(
    demand_id: int,
    data: UpdateStatusRequest,
    background: BackgroundTasks,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Change the status and/or add a feedback. Allowed for the admin and the
    responsibles for the demand."""
    result = await db.execute(select(Demands).where(Demands.id == demand_id))
    demand = result.scalars().first()
    if not demand:
        raise HTTPException(status_code=404, detail="Demanda não encontrada")
    if not await _can_edit(agent, demand, db):
        raise HTTPException(status_code=403, detail="Sem permissão para atualizar esta demanda")

    new_status = data.status
    feedback_text = (data.feedback or "").strip()
    status_changed = None

    if new_status is not None:
        if new_status not in VALID_STATUSES:
            raise HTTPException(
                status_code=400, detail=f"Status inválido. Use: {', '.join(VALID_STATUSES)}"
            )
        if new_status == STATUS_RECUSADA and not feedback_text:
            raise HTTPException(
                status_code=400, detail="Informe o motivo da recusa antes de salvar."
            )
        if new_status != demand.status:
            previous_status = demand.status
            db.add(
                StatusHistory(
                    demand_id=demand.id,
                    from_status=previous_status,
                    to_status=new_status,
                    changed_by=agent.name,
                )
            )
            demand.status = new_status
            status_changed = (previous_status, new_status)

    if feedback_text:
        db.add(Feedbacks(demand_id=demand.id, author=agent.name, message=feedback_text))

    await db.commit()
    await db.refresh(demand)

    if status_changed:
        await notify_status_changed(db, background, demand, agent, *status_changed)
    if feedback_text:
        await notify_feedback(db, background, demand, agent, feedback_text)

    return {"id": demand.id, "status": demand.status, "message": "Demanda atualizada com sucesso"}


@router.post("/{demand_id}/attachments")
async def add_attachment(
    demand_id: int,
    data: AttachmentRequest,
    background: BackgroundTasks,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Attach a previously uploaded file (document/photo/video) to a demand.
    Allowed for the admin and the responsibles for the demand."""
    result = await db.execute(select(Demands).where(Demands.id == demand_id))
    demand = result.scalars().first()
    if not demand:
        raise HTTPException(status_code=404, detail="Demanda não encontrada")
    if not await _can_edit(agent, demand, db):
        raise HTTPException(status_code=403, detail="Sem permissão para anexar arquivos")

    file_key = (data.file_key or "").strip()
    if not file_key:
        raise HTTPException(status_code=400, detail="Arquivo inválido")

    attachment = DemandAttachments(
        demand_id=demand.id,
        file_key=file_key,
        filename=data.filename,
        content_type=data.content_type,
        uploaded_by=agent.name,
        uploaded_by_id=agent.id,
    )
    db.add(attachment)
    await db.commit()
    await db.refresh(attachment)

    await notify_attachment(db, background, demand, agent, data.filename or "")

    return _serialize_attachment(attachment)


@router.delete("/{demand_id}/attachments/{attachment_id}")
async def delete_attachment(
    demand_id: int,
    attachment_id: int,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Remove an attachment. Allowed for the admin or the agent who uploaded it."""
    result = await db.execute(select(Demands).where(Demands.id == demand_id))
    demand = result.scalars().first()
    if not demand:
        raise HTTPException(status_code=404, detail="Demanda não encontrada")
    if not await _can_edit(agent, demand, db):
        raise HTTPException(status_code=403, detail="Sem permissão")

    att_result = await db.execute(
        select(DemandAttachments).where(
            DemandAttachments.id == attachment_id, DemandAttachments.demand_id == demand_id
        )
    )
    attachment = att_result.scalars().first()
    if not attachment:
        raise HTTPException(status_code=404, detail="Anexo não encontrado")
    if agent.role != "admin" and attachment.uploaded_by_id != agent.id:
        raise HTTPException(status_code=403, detail="Apenas quem enviou pode remover o anexo")

    await db.delete(attachment)
    await db.commit()
    return {"message": "Anexo removido"}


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
