import io
import logging
import random
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import delete as sa_delete
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from core.security import (
    BRASILIA_TZ,
    STATUS_RECUSADA,
    TERMINAL_STATUSES,
    VALID_STATUSES,
    hash_password,
)
from dependencies.session_auth import get_current_agent, require_admin
from models.agents import Agents
from models.areas import AreaMembers, Areas, SubareaMembers, Subareas
from models.demands import Demands
from models.history import DemandAssignees, Feedbacks, StatusHistory
from services.demand_helpers import agent_scope, responsible_clause, serialize_demand
from services.notifications import notify_feedback, notify_status_changed

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


# ---------- Schemas ----------
class UpdateStatusRequest(BaseModel):
    status: Optional[str] = None
    feedback: Optional[str] = None  # appended as a new feedback entry


class RegisterAgentRequest(BaseModel):
    name: str
    username: Optional[str] = None
    email: Optional[str] = None
    notify_all: Optional[bool] = False


class UpdateAgentRequest(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    notify_all: Optional[bool] = None


class AssigneeRequest(BaseModel):
    agent_id: int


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


def _normalize_email(raw: Optional[str]) -> Optional[str]:
    """Empty string clears the address; anything else must look like an e-mail."""
    if raw is None:
        return None
    value = raw.strip()
    if not value:
        return ""
    if "@" not in value or value.startswith("@") or value.endswith("@") or " " in value:
        raise HTTPException(status_code=400, detail="E-mail inválido")
    return value


def _open_days(demand: Demands) -> int:
    """Days since creation; frozen at the finish date for terminal statuses."""
    created = _aware(demand.created_at)
    if not created:
        return 0
    end = datetime.now(timezone.utc)
    if demand.status in TERMINAL_STATUSES:
        end = _aware(demand.updated_at) or end
    return max((end - created).days, 0)


# ---------- Demands ----------
@router.get("/demands")
async def list_all_demands(
    status: Optional[str] = Query(None),
    area_id: Optional[int] = Query(None),
    subarea_id: Optional[int] = Query(None),
    agent_id: Optional[int] = Query(None),
    district: Optional[str] = Query(None),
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
    if subarea_id:
        query = query.where(Demands.subarea_id == subarea_id)
    if agent_id:
        query = query.where(Demands.agent_id == agent_id)
    if district:
        query = query.where(Demands.district == district)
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
    background: BackgroundTasks,
    admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Demands).where(Demands.id == demand_id))
    demand = result.scalars().first()
    if not demand:
        raise HTTPException(status_code=404, detail="Demanda não encontrada")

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
                    changed_by=admin.name,
                )
            )
            demand.status = new_status
            status_changed = (previous_status, new_status)

    if feedback_text:
        db.add(Feedbacks(demand_id=demand.id, author=admin.name, message=feedback_text))

    await db.commit()
    await db.refresh(demand)

    if status_changed:
        await notify_status_changed(db, background, demand, admin, *status_changed)
    if feedback_text:
        await notify_feedback(db, background, demand, admin, feedback_text)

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
    by_area = {(row[0] or "Sem categoria"): row[1] for row in area_rows.all()}

    subarea_rows = await db.execute(
        select(Demands.area_name, Demands.subarea_name, func.count(Demands.id))
        .where(Demands.subarea_name.isnot(None))
        .group_by(Demands.area_name, Demands.subarea_name)
    )
    by_subarea = {f"{row[0]} › {row[1]}": row[2] for row in subarea_rows.all()}

    total = (await db.execute(select(func.count(Demands.id)))).scalar() or 0

    return {
        "by_status": by_status,
        "by_agent": by_agent,
        "by_area": by_area,
        "by_subarea": by_subarea,
        "total": total,
    }


# ---------- Manual task assignment ----------
async def _get_demand_or_404(demand_id: int, db: AsyncSession) -> Demands:
    demand = (await db.execute(select(Demands).where(Demands.id == demand_id))).scalars().first()
    if not demand:
        raise HTTPException(status_code=404, detail="Demanda não encontrada")
    return demand


@router.get("/demands/{demand_id}/assignees")
async def list_demand_assignees(
    demand_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Everyone responsible for this demand: derived from the category and
    subcategory ("auto") plus those the admin assigned by hand ("manual")."""
    demand = await _get_demand_or_404(demand_id, db)

    sources: Dict[int, List[str]] = {}

    if demand.area_id is not None:
        rows = await db.execute(
            select(AreaMembers.agent_id).where(AreaMembers.area_id == demand.area_id)
        )
        for (agent_id,) in rows.all():
            sources.setdefault(agent_id, []).append(f"Categoria: {demand.area_name}")

    if demand.subarea_id is not None:
        rows = await db.execute(
            select(SubareaMembers.agent_id).where(SubareaMembers.subarea_id == demand.subarea_id)
        )
        for (agent_id,) in rows.all():
            sources.setdefault(agent_id, []).append(f"Subcategoria: {demand.subarea_name}")

    manual_rows = await db.execute(
        select(DemandAssignees.agent_id, DemandAssignees.assigned_by).where(
            DemandAssignees.demand_id == demand_id
        )
    )
    manual_ids = set()
    for agent_id, assigned_by in manual_rows.all():
        manual_ids.add(agent_id)
        label = f"Atribuído por {assigned_by}" if assigned_by else "Atribuição manual"
        sources.setdefault(agent_id, []).append(label)

    if not sources:
        return {"items": []}

    agents = (
        await db.execute(select(Agents).where(Agents.id.in_(sources.keys())).order_by(Agents.name))
    ).scalars().all()

    return {
        "items": [
            {
                "id": a.id,
                "name": a.name,
                "username": a.username,
                "manual": a.id in manual_ids,
                "reasons": sources.get(a.id, []),
            }
            for a in agents
        ]
    }


@router.post("/demands/{demand_id}/assignees")
async def add_demand_assignee(
    demand_id: int,
    data: AssigneeRequest,
    admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    await _get_demand_or_404(demand_id, db)
    agent = (await db.execute(select(Agents).where(Agents.id == data.agent_id))).scalars().first()
    if not agent or agent.role != "agent":
        raise HTTPException(status_code=404, detail="Usuário não encontrado")

    existing = await db.execute(
        select(DemandAssignees).where(
            DemandAssignees.demand_id == demand_id, DemandAssignees.agent_id == data.agent_id
        )
    )
    if not existing.scalars().first():
        db.add(
            DemandAssignees(
                demand_id=demand_id, agent_id=data.agent_id, assigned_by=admin.name
            )
        )
        await db.commit()
    return {"message": f"Tarefa atribuída a {agent.name}"}


@router.delete("/demands/{demand_id}/assignees/{agent_id}")
async def remove_demand_assignee(
    demand_id: int,
    agent_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    await db.execute(
        sa_delete(DemandAssignees).where(
            DemandAssignees.demand_id == demand_id, DemandAssignees.agent_id == agent_id
        )
    )
    await db.commit()
    return {"message": "Atribuição removida"}


# ---------- Agents ----------
@router.get("/agents")
async def list_agents(
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Agents).where(Agents.role == "agent").order_by(Agents.name))
    return {
        "items": [
            {
                "id": a.id,
                "name": a.name,
                "username": a.username,
                "pin": a.pin,
                "role": a.role,
                "email": a.email,
                "notify_all": bool(a.notify_all),
            }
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
        email=_normalize_email(data.email) or None,
        notify_all=bool(data.notify_all),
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
        "email": agent.email,
        "notify_all": bool(agent.notify_all),
        "message": "Agente cadastrado com sucesso",
    }


@router.put("/agents/{agent_id}")
async def update_agent(
    agent_id: int,
    data: UpdateAgentRequest,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Edit an agent's registration data. Only the admin can do this — users
    never change their own details."""
    result = await db.execute(select(Agents).where(Agents.id == agent_id))
    agent = result.scalars().first()
    if not agent:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")

    if data.name is not None:
        name = data.name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="Nome é obrigatório")
        agent.name = name
    if data.email is not None:
        normalized = _normalize_email(data.email)
        agent.email = normalized or None
    if data.notify_all is not None:
        agent.notify_all = bool(data.notify_all)

    await db.commit()
    await db.refresh(agent)
    return {
        "id": agent.id,
        "name": agent.name,
        "username": agent.username,
        "email": agent.email,
        "notify_all": bool(agent.notify_all),
        "message": "Cadastro atualizado",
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

    # Remove every responsibility link; demands stay in the system.
    await db.execute(sa_delete(AreaMembers).where(AreaMembers.agent_id == agent_id))
    await db.execute(sa_delete(SubareaMembers).where(SubareaMembers.agent_id == agent_id))
    await db.execute(sa_delete(DemandAssignees).where(DemandAssignees.agent_id == agent_id))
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

    # Categories the agent is responsible for
    area_rows = await db.execute(
        select(Areas.id, Areas.name)
        .join(AreaMembers, AreaMembers.area_id == Areas.id)
        .where(AreaMembers.agent_id == agent_id)
        .order_by(Areas.name)
    )
    areas = [{"id": r[0], "name": r[1]} for r in area_rows.all()]

    # Subcategories the agent is responsible for
    subarea_rows = await db.execute(
        select(Subareas.id, Subareas.name, Areas.name)
        .join(SubareaMembers, SubareaMembers.subarea_id == Subareas.id)
        .join(Areas, Areas.id == Subareas.area_id)
        .where(SubareaMembers.agent_id == agent_id)
        .order_by(Areas.name, Subareas.name)
    )
    subareas = [{"id": r[0], "name": r[1], "area_name": r[2]} for r in subarea_rows.all()]

    # Tasks: everything the agent is responsible for, from every source
    area_ids, subarea_ids, assigned_ids = await agent_scope(db, agent_id)
    clause = responsible_clause(area_ids, subarea_ids, assigned_ids)
    tasks = []
    if clause is not None:
        tasks = (
            await db.execute(select(Demands).where(clause).order_by(Demands.created_at.desc()))
        ).scalars().all()

    tasks_by_status: Dict[str, int] = {}
    tasks_by_area: Dict[str, int] = {}
    for t in tasks:
        tasks_by_status[t.status or "enviada"] = tasks_by_status.get(t.status or "enviada", 0) + 1
        key = t.area_name or "Sem categoria"
        if t.subarea_name:
            key = f"{key} › {t.subarea_name}"
        tasks_by_area[key] = tasks_by_area.get(key, 0) + 1

    return {
        "agent": {
            "id": agent.id,
            "name": agent.name,
            "username": agent.username,
            "pin": agent.pin,
            "role": agent.role,
            "email": agent.email,
            "notify_all": bool(agent.notify_all),
        },
        "stats": {
            "total": len(demands),
            "by_status": by_status,
            "by_area": by_area,
            "task_count": len(tasks),
            "tasks_by_status": tasks_by_status,
            "tasks_by_area": tasks_by_area,
        },
        "areas": areas,
        "subareas": subareas,
        "demands": [
            {
                "id": d.id,
                "requester_name": d.requester_name,
                "area_name": d.area_name,
                "subarea_name": d.subarea_name,
                "status": d.status,
                "description": d.description,
                "created_at": d.created_at.isoformat() if d.created_at else None,
            }
            for d in demands
        ],
        "tasks": [
            {
                "id": t.id,
                "requester_name": t.requester_name,
                "area_name": t.area_name,
                "subarea_name": t.subarea_name,
                "status": t.status,
                "agent_name": t.agent_name,
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in tasks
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
    subarea_id: Optional[int] = Query(None),
    agent_id: Optional[int] = Query(None),
    district: Optional[str] = Query(None),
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
    if subarea_id:
        query = query.where(Demands.subarea_id == subarea_id)
    if agent_id:
        query = query.where(Demands.agent_id == agent_id)
    if district:
        query = query.where(Demands.district == district)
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

    # Preload the responsibles of every demand in one pass
    responsibles_by_demand: Dict[int, List[str]] = {}
    if demand_ids:
        area_ids_in_page = {d.area_id for d in demands if d.area_id is not None}
        subarea_ids_in_page = {d.subarea_id for d in demands if d.subarea_id is not None}

        by_area_members: Dict[int, List[str]] = {}
        if area_ids_in_page:
            rows = await db.execute(
                select(AreaMembers.area_id, Agents.name)
                .join(Agents, Agents.id == AreaMembers.agent_id)
                .where(AreaMembers.area_id.in_(area_ids_in_page))
            )
            for area, name in rows.all():
                by_area_members.setdefault(area, []).append(name)

        by_subarea_members: Dict[int, List[str]] = {}
        if subarea_ids_in_page:
            rows = await db.execute(
                select(SubareaMembers.subarea_id, Agents.name)
                .join(Agents, Agents.id == SubareaMembers.agent_id)
                .where(SubareaMembers.subarea_id.in_(subarea_ids_in_page))
            )
            for sub, name in rows.all():
                by_subarea_members.setdefault(sub, []).append(name)

        manual_rows = await db.execute(
            select(DemandAssignees.demand_id, Agents.name)
            .join(Agents, Agents.id == DemandAssignees.agent_id)
            .where(DemandAssignees.demand_id.in_(demand_ids))
        )
        by_manual: Dict[int, List[str]] = {}
        for did, name in manual_rows.all():
            by_manual.setdefault(did, []).append(name)

        for d in demands:
            names = []
            names.extend(by_area_members.get(d.area_id, []))
            names.extend(by_subarea_members.get(d.subarea_id, []))
            names.extend(by_manual.get(d.id, []))
            responsibles_by_demand[d.id] = list(dict.fromkeys(names))

    wb = Workbook()
    ws = wb.active
    ws.title = "Demandas"
    headers = [
        "ID", "Agente", "Solicitante", "Nascimento", "Telefone", "WhatsApp", "Aceita comunicados",
        "CEP", "Endereço", "Bairro", "Distrito", "Ponto de referência",
        "Local da demanda", "Categoria", "Subcategoria", "Descrição",
        "Status", "Dias em aberto", "Responsáveis", "Feedbacks",
        "Latitude", "Longitude", "Assinatura", "Data de cadastro",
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

        if d.demand_same_address is False:
            demand_location = ", ".join(
                p for p in [d.demand_address, d.demand_neighborhood, d.demand_district] if p
            )
        else:
            demand_location = "Mesmo endereço do solicitante"

        ws.append([
            d.id,
            d.agent_name,
            d.requester_name,
            d.requester_birthdate or "",
            d.requester_phone,
            "Sim" if d.has_whatsapp else "Não",
            "Sim" if d.accepts_updates else "Não",
            d.cep or "",
            d.address or "",
            d.neighborhood or "",
            d.district or "",
            d.reference_point or "",
            demand_location,
            d.area_name or "",
            d.subarea_name or "",
            d.description or "",
            d.status,
            _open_days(d),
            ", ".join(responsibles_by_demand.get(d.id, [])),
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
