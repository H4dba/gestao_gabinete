"""Cadastro de currículos.

O agente cadastra em campo pelo celular; o administrador acompanha a situação
profissional de cada candidato (Aguardando Vaga / Trabalhando / Demitido),
filtra, baixa o PDF e exporta tudo para Excel.
"""
import io
import logging
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.catalogs import (
    CURRICULO_AGUARDANDO_VAGA,
    EDUCATION_SUPERIOR,
    EDUCATION_TECNICO,
    VALID_CURRICULO_STATUSES,
    VALID_EDUCATION,
    curriculo_status_label,
    education_label,
)
from core.database import get_db
from core.security import BRASILIA_TZ
from dependencies.session_auth import get_current_agent, require_admin
from models.agents import Agents
from models.curriculos import CurriculoStatusHistory, Curriculos

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/curriculos", tags=["curriculos"])
admin_router = APIRouter(prefix="/api/v1/admin/curriculos", tags=["curriculos-admin"])


# ---------- Schemas ----------
class CurriculoRequest(BaseModel):
    full_name: str
    birth_date: Optional[str] = None
    address: Optional[str] = None
    neighborhood: Optional[str] = None
    profession: Optional[str] = None
    education: str
    passaporte_universitario: Optional[bool] = False
    passaporte_tecnico: Optional[bool] = False
    file_key: Optional[str] = None
    filename: Optional[str] = None
    content_type: Optional[str] = None
    referred_by: Optional[str] = None


class UpdateCurriculoStatusRequest(BaseModel):
    status: str


# ---------- Helpers ----------
def _iso(dt):
    return dt.isoformat() if dt else None


def serialize_curriculo(c: Curriculos) -> dict:
    return {
        "id": c.id,
        "agent_id": c.agent_id,
        "agent_name": c.agent_name,
        "full_name": c.full_name,
        "birth_date": c.birth_date,
        "address": c.address,
        "neighborhood": c.neighborhood,
        "profession": c.profession,
        "education": c.education,
        "education_label": education_label(c.education),
        "passaporte_universitario": bool(c.passaporte_universitario),
        "passaporte_tecnico": bool(c.passaporte_tecnico),
        "file_key": c.file_key,
        "filename": c.filename,
        "content_type": c.content_type,
        "file_url": f"/api/v1/files/{c.file_key}" if c.file_key else None,
        "has_pdf": bool(c.file_key),
        "referred_by": c.referred_by,
        "status": c.status,
        "status_label": curriculo_status_label(c.status),
        "created_at": _iso(c.created_at),
        "updated_at": _iso(c.updated_at),
    }


def _validated_passports(data: CurriculoRequest) -> tuple:
    """The passport checkboxes only exist under their own education level;
    anything else is dropped so the data can't contradict the form."""
    universitario = bool(data.passaporte_universitario) and data.education == EDUCATION_SUPERIOR
    tecnico = bool(data.passaporte_tecnico) and data.education == EDUCATION_TECNICO
    return universitario, tecnico


async def _get_curriculo_or_404(curriculo_id: int, db: AsyncSession) -> Curriculos:
    result = await db.execute(select(Curriculos).where(Curriculos.id == curriculo_id))
    curriculo = result.scalars().first()
    if not curriculo:
        raise HTTPException(status_code=404, detail="Currículo não encontrado")
    return curriculo


def _can_view(agent: Agents, curriculo: Curriculos) -> bool:
    return agent.role == "admin" or curriculo.agent_id == agent.id


def _apply_filters(query, *, education, profession, neighborhood, passaporte_universitario,
                   passaporte_tecnico, has_pdf, status, agent_id, q):
    """Shared by the admin list, the counters and the Excel export."""
    if education:
        query = query.where(Curriculos.education == education)
    if profession:
        query = query.where(Curriculos.profession == profession)
    if neighborhood:
        query = query.where(Curriculos.neighborhood == neighborhood)
    if passaporte_universitario is not None:
        query = query.where(Curriculos.passaporte_universitario.is_(passaporte_universitario))
    if passaporte_tecnico is not None:
        query = query.where(Curriculos.passaporte_tecnico.is_(passaporte_tecnico))
    if has_pdf is not None:
        if has_pdf:
            query = query.where(Curriculos.file_key.isnot(None), Curriculos.file_key != "")
        else:
            query = query.where((Curriculos.file_key.is_(None)) | (Curriculos.file_key == ""))
    if status:
        query = query.where(Curriculos.status == status)
    if agent_id:
        query = query.where(Curriculos.agent_id == agent_id)
    if q:
        like = f"%{q}%"
        query = query.where(Curriculos.full_name.ilike(like))
    return query


# ---------- Agente ----------
@router.get("/my")
async def get_my_curriculos(
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Currículos cadastrados pelo próprio agente, com o status atual."""
    result = await db.execute(
        select(Curriculos)
        .where(Curriculos.agent_id == agent.id)
        .order_by(Curriculos.created_at.desc())
    )
    items = result.scalars().all()
    return {"items": [serialize_curriculo(c) for c in items], "total": len(items)}


@router.post("")
async def create_curriculo(
    data: CurriculoRequest,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Cadastra um currículo. O status inicial é sempre 'Aguardando Vaga'."""
    if data.education not in VALID_EDUCATION:
        raise HTTPException(status_code=400, detail="Escolaridade inválida")
    if not (data.full_name or "").strip():
        raise HTTPException(status_code=400, detail="Informe o nome completo")

    universitario, tecnico = _validated_passports(data)

    curriculo = Curriculos(
        agent_id=agent.id,
        agent_name=agent.name,
        full_name=data.full_name.strip(),
        birth_date=data.birth_date or "",
        address=data.address or "",
        neighborhood=(data.neighborhood or "").strip(),
        profession=data.profession or "",
        education=data.education,
        passaporte_universitario=universitario,
        passaporte_tecnico=tecnico,
        file_key=data.file_key or None,
        filename=data.filename or None,
        content_type=data.content_type or None,
        referred_by=data.referred_by or "",
        status=CURRICULO_AGUARDANDO_VAGA,
    )
    db.add(curriculo)
    await db.commit()
    await db.refresh(curriculo)

    db.add(
        CurriculoStatusHistory(
            curriculo_id=curriculo.id,
            from_status=None,
            to_status=CURRICULO_AGUARDANDO_VAGA,
            changed_by=agent.name,
        )
    )
    await db.commit()

    return {
        "id": curriculo.id,
        "full_name": curriculo.full_name,
        "status": curriculo.status,
        "message": "Currículo cadastrado com sucesso",
    }


@router.get("/{curriculo_id}")
async def get_curriculo(
    curriculo_id: int,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    curriculo = await _get_curriculo_or_404(curriculo_id, db)
    if not _can_view(agent, curriculo):
        raise HTTPException(status_code=403, detail="Sem permissão para ver este currículo")
    return serialize_curriculo(curriculo)


@router.put("/{curriculo_id}")
async def update_curriculo(
    curriculo_id: int,
    data: CurriculoRequest,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Edita os dados cadastrais. O status só muda pelo endpoint do admin."""
    curriculo = await _get_curriculo_or_404(curriculo_id, db)
    if not _can_view(agent, curriculo):
        raise HTTPException(status_code=403, detail="Sem permissão para editar este currículo")
    if data.education not in VALID_EDUCATION:
        raise HTTPException(status_code=400, detail="Escolaridade inválida")

    universitario, tecnico = _validated_passports(data)

    curriculo.full_name = data.full_name.strip()
    curriculo.birth_date = data.birth_date or ""
    curriculo.address = data.address or ""
    curriculo.neighborhood = (data.neighborhood or "").strip()
    curriculo.profession = data.profession or ""
    curriculo.education = data.education
    curriculo.passaporte_universitario = universitario
    curriculo.passaporte_tecnico = tecnico
    curriculo.file_key = data.file_key or None
    curriculo.filename = data.filename or None
    curriculo.content_type = data.content_type or None
    curriculo.referred_by = data.referred_by or ""
    await db.commit()

    return {"id": curriculo.id, "message": "Currículo atualizado com sucesso"}


@router.get("/{curriculo_id}/history")
async def get_curriculo_history(
    curriculo_id: int,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Histórico de mudanças de status, com data e hora."""
    curriculo = await _get_curriculo_or_404(curriculo_id, db)
    if not _can_view(agent, curriculo):
        raise HTTPException(status_code=403, detail="Sem permissão para ver este currículo")

    rows = (
        await db.execute(
            select(CurriculoStatusHistory)
            .where(CurriculoStatusHistory.curriculo_id == curriculo_id)
            .order_by(CurriculoStatusHistory.created_at)
        )
    ).scalars().all()

    return {
        "status_history": [
            {
                "id": h.id,
                "from_status": h.from_status,
                "to_status": h.to_status,
                "to_status_label": curriculo_status_label(h.to_status),
                "changed_by": h.changed_by,
                "created_at": _iso(h.created_at),
            }
            for h in rows
        ]
    }


# ---------- Admin ----------
@admin_router.get("/facets")
async def curriculo_facets(
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Profissões e bairros efetivamente cadastrados, para montar os filtros."""
    professions = (
        await db.execute(
            select(Curriculos.profession)
            .where(Curriculos.profession.isnot(None), Curriculos.profession != "")
            .distinct()
            .order_by(Curriculos.profession)
        )
    ).scalars().all()
    neighborhoods = (
        await db.execute(
            select(Curriculos.neighborhood)
            .where(Curriculos.neighborhood.isnot(None), Curriculos.neighborhood != "")
            .distinct()
            .order_by(Curriculos.neighborhood)
        )
    ).scalars().all()
    return {"professions": list(professions), "neighborhoods": list(neighborhoods)}


@admin_router.get("/export.xlsx")
async def export_curriculos_xlsx(
    education: Optional[str] = Query(None),
    profession: Optional[str] = Query(None),
    neighborhood: Optional[str] = Query(None),
    passaporte_universitario: Optional[bool] = Query(None),
    passaporte_tecnico: Optional[bool] = Query(None),
    has_pdf: Optional[bool] = Query(None),
    status: Optional[str] = Query(None),
    agent_id: Optional[int] = Query(None),
    q: Optional[str] = Query(None),
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    from openpyxl import Workbook

    query = _apply_filters(
        select(Curriculos),
        education=education,
        profession=profession,
        neighborhood=neighborhood,
        passaporte_universitario=passaporte_universitario,
        passaporte_tecnico=passaporte_tecnico,
        has_pdf=has_pdf,
        status=status,
        agent_id=agent_id,
        q=q,
    ).order_by(Curriculos.created_at.desc())
    curriculos = (await db.execute(query)).scalars().all()

    wb = Workbook()
    ws = wb.active
    ws.title = "Currículos"
    ws.append([
        "ID", "Nome completo", "Data de nascimento", "Endereço", "Bairro",
        "Profissão", "Escolaridade", "Passaporte Universitário", "Passaporte Técnico",
        "Currículo anexado", "Indicado por", "Status", "Agente", "Data de cadastro",
    ])

    def fmt_dt(dt):
        if not dt:
            return ""
        if dt.tzinfo is None:
            return dt.strftime("%d/%m/%Y %H:%M")
        return dt.astimezone(BRASILIA_TZ).strftime("%d/%m/%Y %H:%M")

    def fmt_date(value: Optional[str]) -> str:
        """birth_date is stored as ISO 'YYYY-MM-DD' (what <input type=date> gives)."""
        if not value:
            return ""
        try:
            return datetime.fromisoformat(value).strftime("%d/%m/%Y")
        except ValueError:
            return value

    for c in curriculos:
        ws.append([
            c.id,
            c.full_name,
            fmt_date(c.birth_date),
            c.address or "",
            c.neighborhood or "",
            c.profession or "",
            education_label(c.education),
            "Sim" if c.passaporte_universitario else "Não",
            "Sim" if c.passaporte_tecnico else "Não",
            "Sim" if c.file_key else "Não",
            c.referred_by or "",
            curriculo_status_label(c.status),
            c.agent_name,
            fmt_dt(c.created_at),
        ])

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)
    filename = f"curriculos_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
    return StreamingResponse(
        buffer,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@admin_router.get("")
async def list_all_curriculos(
    education: Optional[str] = Query(None),
    profession: Optional[str] = Query(None),
    neighborhood: Optional[str] = Query(None),
    passaporte_universitario: Optional[bool] = Query(None),
    passaporte_tecnico: Optional[bool] = Query(None),
    has_pdf: Optional[bool] = Query(None),
    status: Optional[str] = Query(None),
    agent_id: Optional[int] = Query(None),
    q: Optional[str] = Query(None),
    sort: str = Query("-created_at"),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    filters = dict(
        education=education,
        profession=profession,
        neighborhood=neighborhood,
        passaporte_universitario=passaporte_universitario,
        passaporte_tecnico=passaporte_tecnico,
        has_pdf=has_pdf,
        agent_id=agent_id,
        q=q,
    )
    query = _apply_filters(select(Curriculos), status=status, **filters)

    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar() or 0

    # The panel always shows the full breakdown, so the counters ignore the
    # status filter (but honour every other one).
    counters_query = _apply_filters(
        select(Curriculos.status, func.count()), status=None, **filters
    ).group_by(Curriculos.status)
    counters = {s: 0 for s in VALID_CURRICULO_STATUSES}
    for row_status, count in (await db.execute(counters_query)).all():
        counters[row_status] = count

    if sort.startswith("-"):
        field = sort[1:]
        if hasattr(Curriculos, field):
            query = query.order_by(getattr(Curriculos, field).desc())
    elif hasattr(Curriculos, sort):
        query = query.order_by(getattr(Curriculos, sort).asc())

    query = query.offset(skip).limit(limit)
    items = (await db.execute(query)).scalars().all()

    return {
        "items": [serialize_curriculo(c) for c in items],
        "total": total,
        "skip": skip,
        "limit": limit,
        "counters": counters,
    }


@admin_router.put("/{curriculo_id}/status")
async def update_curriculo_status(
    curriculo_id: int,
    data: UpdateCurriculoStatusRequest,
    admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Só o administrador muda o status; cada mudança vira uma linha no histórico."""
    curriculo = await _get_curriculo_or_404(curriculo_id, db)
    if data.status not in VALID_CURRICULO_STATUSES:
        raise HTTPException(status_code=400, detail="Status inválido")

    if data.status != curriculo.status:
        db.add(
            CurriculoStatusHistory(
                curriculo_id=curriculo.id,
                from_status=curriculo.status,
                to_status=data.status,
                changed_by=admin.name,
            )
        )
        curriculo.status = data.status
        await db.commit()

    return {
        "id": curriculo.id,
        "status": curriculo.status,
        "message": "Status atualizado com sucesso",
    }


@admin_router.delete("/{curriculo_id}")
async def delete_curriculo(
    curriculo_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    curriculo = await _get_curriculo_or_404(curriculo_id, db)
    history = (
        await db.execute(
            select(CurriculoStatusHistory).where(
                CurriculoStatusHistory.curriculo_id == curriculo_id
            )
        )
    ).scalars().all()
    for h in history:
        await db.delete(h)
    await db.delete(curriculo)
    await db.commit()
    return {"message": "Currículo excluído com sucesso"}
