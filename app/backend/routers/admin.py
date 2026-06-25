import io
import logging
import random
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.security import (
    STATUS_RECUSADA,
    VALID_STATUSES,
    hash_password,
)

BRASILIA_TZ = timezone(timedelta(hours=-3))
from dependencies.session_auth import get_current_agent, require_admin
from models.agents import Agents
from models.areas import AreaMembers, Areas
from models.demands import Demands
from models.history import Feedbacks, StatusHistory
from services.demand_helpers import serialize_demand

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


# ---------- Schemas ----------
class UpdateStatusRequest(BaseModel):
    status: Optional[str] = None
    feedback: Optional[str] = None  # appended as a new feedback entry


class RegisterAgentRequest(BaseModel):
    name: str
    username: Optional[str] = None


# ---------- Helpers ----------
def _strip_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))


async def _generate_username(name: str, db: AsyncSession) -> str:
    cleaned = _strip_accents(name).lower().strip()
    tokens = [t for t in cleaned.replace("-", " ").split() if t.isalnum() or t.isalpha()]
    if not tokens:
        base = "usuario"
    elif len(tokens) == 1:
        base = tokens[0]
    else:
        base = f"{tokens[0]}.{tokens[-1]}"

    candidate = base
    n = 1
    while True:
        existing = await db.execute(select(Agents).where(Agents.username == candidate))
        if not existing.scalars().first():
            return candidate
        n += 1
        candidate = f"{base}{n}"


def _new_pin() -> str:
    return str(random.randint(1000, 9999))


def _aware(dt):
    if dt is not None and dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


# ---------- Demands ----------
@router.get("/demands")
async def list_all_demands(
    status: Optional[str] = Query(None),
    area_id: Optional[int] = Query(None),
    agent_id: Optional[int] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    sort: str = Query("-created_at"),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    query = select(Demands)
    if status:
        query = query.where(Demands.status == status)
    if area_id:
        query = query.where(Demands.area_id == area_id)
    if agent_id:
        query = query.where(Demands.agent_id == agent_id)
    if date_from:
        try:
            query = query.where(Demands.created_at >= datetime.fromisoformat(date_from))
        except ValueError:
            pass
    if date_to:
        try:
            query = query.where(Demands.created_at <= datetime.fromisoformat(date_to))
        except ValueError:
            pass

    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    # "open_time" = oldest first (most days open)
    if sort == "open_time":
        query = query.order_by(Demands.created_at.asc())
    elif sort.startswith("-"):
        field = sort[1:]
        if hasattr(Demands, field):
            query = query.order_by(getattr(Demands, field).desc())
    elif hasattr(Demands, sort):
        query = query.order_by(getattr(Demands, sort).asc())

    query = query.offset(skip).limit(limit)
    items = (await db.execute(query)).scalars().all()

    return {
        "items": [serialize_demand(d) for d in items],
        "total": total,
        "skip": skip,
        "limit": limit,
    }


@router.put("/demands/{demand_id}/status")
async def update_demand_status(
    demand_id: int,
    data: UpdateStatusRequest,
    admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Demands).where(Demands.id == demand_id))
    demand = result.scalars().first()
    if not demand:
        raise HTTPException(status_code=404, detail="Demanda não encontrada")

    new_status = data.status
    feedback_text = (data.feedback or "").strip()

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
            db.add(
                StatusHistory(
                    demand_id=demand.id,
                    from_status=demand.status,
                    to_status=new_status,
                    changed_by=admin.name,
                )
            )
            demand.status = new_status

    if feedback_text:
        db.add(Feedbacks(demand_id=demand.id, author=admin.name, message=feedback_text))

    await db.commit()
    await db.refresh(demand)
    return {"id": demand.id, "status": demand.status, "message": "Demanda atualizada com sucesso"}


@router.get("/stats")
async def get_stats(
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    status_rows = await db.execute(
        select(Demands.status, func.count(Demands.id)).group_by(Demands.status)
    )
    by_status = {row[0] or "enviada": row[1] for row in status_rows.all()}

    agent_rows = await db.execute(
        select(Demands.agent_name, func.count(Demands.id)).group_by(Demands.agent_name)
    )
    by_agent = {row[0]: row[1] for row in agent_rows.all()}

    area_rows = await db.execute(
        select(Demands.area_name, func.count(Demands.id)).group_by(Demands.area_name)
    )
    by_area = {(row[0] or "Sem área"): row[1] for row in area_rows.all()}

    total = (await db.execute(select(func.count(Demands.id)))).scalar() or 0

    return {"by_status": by_status, "by_agent": by_agent, "by_area": by_area, "total": total}


# ---------- Agents ----------
@router.get("/agents")
async def list_agents(
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Agents).where(Agents.role == "agent").order_by(Agents.name))
    return {
        "items": [
            {"id": a.id, "name": a.name, "username": a.username, "pin": a.pin, "role": a.role}
            for a in result.scalars().all()
        ]
    }


@router.post("/agents")
async def register_agent(
    data: RegisterAgentRequest,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    name = (data.name or "").strip()
    if not name:
        raise HTTPException(status_code=400, detail="Nome é obrigatório")

    username = (data.username or "").strip().lower()
    if username:
        existing = await db.execute(select(Agents).where(Agents.username == username))
        if existing.scalars().first():
            raise HTTPException(status_code=400, detail="Nome de usuário já existe")
    else:
        username = await _generate_username(name, db)

    pin = _new_pin()
    agent = Agents(
        name=name,
        username=username,
        pin=pin,
        password_hash=hash_password(pin),
        role="agent",
    )
    db.add(agent)
    await db.commit()
    await db.refresh(agent)

    return {
        "id": agent.id,
        "name": agent.name,
        "username": agent.username,
        "pin": agent.pin,
        "role": agent.role,
        "message": "Agente cadastrado com sucesso",
    }


@router.post("/agents/{agent_id}/reset-password")
async def reset_agent_password(
    agent_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Agents).where(Agents.id == agent_id))
    agent = result.scalars().first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agente não encontrado")

    pin = _new_pin()
    agent.pin = pin
    agent.password_hash = hash_password(pin)
    agent.failed_attempts = 0
    agent.locked_until = None
    await db.commit()
    return {"id": agent.id, "pin": pin, "message": "Senha redefinida"}


@router.delete("/agents/{agent_id}")
async def delete_agent(
    agent_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Agents).where(Agents.id == agent_id))
    agent = result.scalars().first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agente não encontrado")
    if agent.role == "admin":
        raise HTTPException(status_code=400, detail="Não é possível excluir um administrador")

    # Remove area memberships; demands stay in the system.
    from sqlalchemy import delete as sa_delete

    await db.execute(sa_delete(AreaMembers).where(AreaMembers.agent_id == agent_id))
    await db.delete(agent)
    await db.commit()
    return {"message": "Agente excluído com sucesso"}


@router.get("/agents/{agent_id}/profile")
async def get_agent_profile(
    agent_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Agents).where(Agents.id == agent_id))
    agent = result.scalars().first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agente não encontrado")

    demands = (
        await db.execute(
            select(Demands).where(Demands.agent_id == agent_id).order_by(Demands.created_at.desc())
        )
    ).scalars().all()

    by_status: Dict[str, int] = {}
    by_area: Dict[str, int] = {}
    for d in demands:
        by_status[d.status or "enviada"] = by_status.get(d.status or "enviada", 0) + 1
        key = d.area_name or "Sem área"
        by_area[key] = by_area.get(key, 0) + 1

    # Areas the agent is responsible for
    area_rows = await db.execute(
        select(Areas.id, Areas.name)
        .join(AreaMembers, AreaMembers.area_id == Areas.id)
        .where(AreaMembers.agent_id == agent_id)
        .order_by(Areas.name)
    )
    areas = [{"id": r[0], "name": r[1]} for r in area_rows.all()]

    # Tasks assigned via areas
    area_ids = [a["id"] for a in areas]
    task_count = 0
    if area_ids:
        task_count = (
            await db.execute(
                select(func.count(Demands.id)).where(Demands.area_id.in_(area_ids))
            )
        ).scalar() or 0

    return {
        "agent": {
            "id": agent.id,
            "name": agent.name,
            "username": agent.username,
            "pin": agent.pin,
            "role": agent.role,
        },
        "stats": {"total": len(demands), "by_status": by_status, "by_area": by_area, "task_count": task_count},
        "areas": areas,
        "demands": [
            {
                "id": d.id,
                "requester_name": d.requester_name,
                "area_name": d.area_name,
                "status": d.status,
                "description": d.description,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in demands
        ],
    }


@router.get("/me")
async def get_my_role(agent: Agents = Depends(get_current_agent)):
    return {"role": agent.role, "name": agent.name, "id": agent.id}


# ---------- Excel export ----------
@router.get("/export.xlsx")
async def export_xlsx(
    status: Optional[str] = Query(None),
    area_id: Optional[int] = Query(None),
    agent_id: Optional[int] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from openpyxl import Workbook

    query = select(Demands)
    if status:
        query = query.where(Demands.status == status)
    if area_id:
        query = query.where(Demands.area_id == area_id)
    if agent_id:
        query = query.where(Demands.agent_id == agent_id)
    if date_from:
        try:
            query = query.where(Demands.created_at >= datetime.fromisoformat(date_from))
        except ValueError:
            pass
    if date_to:
        try:
            query = query.where(Demands.created_at <= datetime.fromisoformat(date_to))
        except ValueError:
            pass
    query = query.order_by(Demands.created_at.desc())
    demands = (await db.execute(query)).scalars().all()

    # Preload feedbacks per demand
    demand_ids = [d.id for d in demands]
    feedbacks_by_demand: Dict[int, List[Feedbacks]] = {}
    if demand_ids:
        fb_rows = (
            await db.execute(
                select(Feedbacks).where(Feedbacks.demand_id.in_(demand_ids)).order_by(Feedbacks.created_at)
            )
        ).scalars().all()
        for f in fb_rows:
            feedbacks_by_demand.setdefault(f.demand_id, []).append(f)

    wb = Workbook()
    ws = wb.active
    ws.title = "Demandas"
    headers = [
        "ID", "Agente", "Solicitante", "Nascimento", "Telefone", "WhatsApp", "Aceita comunicados",
        "Endereço", "Bairro", "Distrito", "Ponto de referência", "Área", "Descrição",
        "Status", "Feedbacks", "Latitude", "Longitude", "Assinatura", "Data de cadastro",
    ]
    ws.append(headers)

    def fmt_dt(dt):
        dt = _aware(dt)
        if not dt:
            return ""
        return dt.astimezone(BRASILIA_TZ).strftime("%d/%m/%Y %H:%M")

    for d in demands:
        signature = f"Solicitação registrada por {d.agent_name} em {fmt_dt(d.created_at)}"
        fbs = feedbacks_by_demand.get(d.id, [])
        fb_text = " | ".join(f"[{fmt_dt(f.created_at)}] {f.author}: {f.message}" for f in fbs)
        ws.append([
            d.id,
            d.agent_name,
            d.requester_name,
            d.requester_birthdate or "",
            d.requester_phone,
            "Sim" if d.has_whatsapp else "Não",
            "Sim" if d.accepts_updates else "Não",
            d.address or "",
            d.neighborhood or "",
            d.district or "",
            d.reference_point or "",
            d.area_name or "",
            d.description or "",
            d.status,
            fb_text,
            d.latitude if d.latitude is not None else "",
            d.longitude if d.longitude is not None else "",
            signature,
            fmt_dt(d.created_at),
        ])

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    filename = f"demandas_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
