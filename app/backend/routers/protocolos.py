"""Cadastro de protocolos.

O agente registra o protocolo (título, ementa e PDF). O administrador lança o
histórico de movimentação — andamentos em texto livre, com PDF opcional. O
agente acompanha a tramitação em modo somente leitura.
"""
import logging
from datetime import datetime
from typing import Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.database import get_db
from dependencies.session_auth import get_current_agent, require_admin
from models.agents import Agents
from models.protocolos import ProtocoloMovements, Protocolos

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/protocolos", tags=["protocolos"])
admin_router = APIRouter(prefix="/api/v1/admin/protocolos", tags=["protocolos-admin"])


# ---------- Schemas ----------
class ProtocoloRequest(BaseModel):
    title: str
    summary: str
    file_key: Optional[str] = None
    filename: Optional[str] = None
    content_type: Optional[str] = None


class MovementRequest(BaseModel):
    description: str
    file_key: Optional[str] = None
    filename: Optional[str] = None
    content_type: Optional[str] = None


# ---------- Helpers ----------
def _iso(dt):
    return dt.isoformat() if dt else None


def serialize_protocolo(p: Protocolos, movements_count: int = 0) -> dict:
    return {
        "id": p.id,
        "agent_id": p.agent_id,
        "agent_name": p.agent_name,
        "title": p.title,
        "summary": p.summary,
        "file_key": p.file_key,
        "filename": p.filename,
        "content_type": p.content_type,
        "file_url": f"/api/v1/files/{p.file_key}" if p.file_key else None,
        "has_pdf": bool(p.file_key),
        "movements_count": movements_count,
        "created_at": _iso(p.created_at),
        "updated_at": _iso(p.updated_at),
    }


def serialize_movement(m: ProtocoloMovements) -> dict:
    return {
        "id": m.id,
        "protocolo_id": m.protocolo_id,
        "description": m.description,
        "file_key": m.file_key,
        "filename": m.filename,
        "content_type": m.content_type,
        "file_url": f"/api/v1/files/{m.file_key}" if m.file_key else None,
        "author": m.author,
        "author_id": m.author_id,
        "created_at": _iso(m.created_at),
    }


async def _get_protocolo_or_404(protocolo_id: int, db: AsyncSession) -> Protocolos:
    result = await db.execute(select(Protocolos).where(Protocolos.id == protocolo_id))
    protocolo = result.scalars().first()
    if not protocolo:
        raise HTTPException(status_code=404, detail="Protocolo não encontrado")
    return protocolo


def _can_view(agent: Agents, protocolo: Protocolos) -> bool:
    return agent.role == "admin" or protocolo.agent_id == agent.id


async def _movement_counts(db: AsyncSession, protocolo_ids: List[int]) -> Dict[int, int]:
    """One query for the whole page instead of one per protocol."""
    if not protocolo_ids:
        return {}
    rows = await db.execute(
        select(ProtocoloMovements.protocolo_id, func.count())
        .where(ProtocoloMovements.protocolo_id.in_(protocolo_ids))
        .group_by(ProtocoloMovements.protocolo_id)
    )
    return {pid: count for pid, count in rows.all()}


# ---------- Agente ----------
@router.get("/my")
async def get_my_protocolos(
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Protocolos cadastrados pelo próprio agente."""
    items = (
        await db.execute(
            select(Protocolos)
            .where(Protocolos.agent_id == agent.id)
            .order_by(Protocolos.created_at.desc())
        )
    ).scalars().all()
    counts = await _movement_counts(db, [p.id for p in items])
    return {
        "items": [serialize_protocolo(p, counts.get(p.id, 0)) for p in items],
        "total": len(items),
    }


@router.post("")
async def create_protocolo(
    data: ProtocoloRequest,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    if not (data.title or "").strip():
        raise HTTPException(status_code=400, detail="Informe o título do protocolo")
    if not (data.summary or "").strip():
        raise HTTPException(status_code=400, detail="Informe a ementa do protocolo")

    protocolo = Protocolos(
        agent_id=agent.id,
        agent_name=agent.name,
        title=data.title.strip(),
        summary=data.summary.strip(),
        file_key=data.file_key or None,
        filename=data.filename or None,
        content_type=data.content_type or None,
    )
    db.add(protocolo)
    await db.commit()
    await db.refresh(protocolo)

    return {
        "id": protocolo.id,
        "title": protocolo.title,
        "message": "Protocolo cadastrado com sucesso",
    }


@router.get("/{protocolo_id}")
async def get_protocolo(
    protocolo_id: int,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    protocolo = await _get_protocolo_or_404(protocolo_id, db)
    if not _can_view(agent, protocolo):
        raise HTTPException(status_code=403, detail="Sem permissão para ver este protocolo")
    counts = await _movement_counts(db, [protocolo.id])
    return serialize_protocolo(protocolo, counts.get(protocolo.id, 0))


@router.put("/{protocolo_id}")
async def update_protocolo(
    protocolo_id: int,
    data: ProtocoloRequest,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    protocolo = await _get_protocolo_or_404(protocolo_id, db)
    if not _can_view(agent, protocolo):
        raise HTTPException(status_code=403, detail="Sem permissão para editar este protocolo")
    if not (data.title or "").strip():
        raise HTTPException(status_code=400, detail="Informe o título do protocolo")
    if not (data.summary or "").strip():
        raise HTTPException(status_code=400, detail="Informe a ementa do protocolo")

    protocolo.title = data.title.strip()
    protocolo.summary = data.summary.strip()
    protocolo.file_key = data.file_key or None
    protocolo.filename = data.filename or None
    protocolo.content_type = data.content_type or None
    await db.commit()

    return {"id": protocolo.id, "message": "Protocolo atualizado com sucesso"}


@router.get("/{protocolo_id}/movements")
async def get_protocolo_movements(
    protocolo_id: int,
    agent: Agents = Depends(get_current_agent),
    db: AsyncSession = Depends(get_db),
):
    """Histórico de movimentação, em ordem cronológica. Somente leitura para o agente."""
    protocolo = await _get_protocolo_or_404(protocolo_id, db)
    if not _can_view(agent, protocolo):
        raise HTTPException(status_code=403, detail="Sem permissão para ver este protocolo")

    rows = (
        await db.execute(
            select(ProtocoloMovements)
            .where(ProtocoloMovements.protocolo_id == protocolo_id)
            .order_by(ProtocoloMovements.created_at)
        )
    ).scalars().all()
    return {"items": [serialize_movement(m) for m in rows], "total": len(rows)}


# ---------- Admin ----------
@admin_router.get("")
async def list_all_protocolos(
    agent_id: Optional[int] = Query(None),
    q: Optional[str] = Query(None),
    date_from: Optional[str] = Query(None),
    date_to: Optional[str] = Query(None),
    sort: str = Query("-created_at"),
    skip: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=1000),
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    query = select(Protocolos)
    if agent_id:
        query = query.where(Protocolos.agent_id == agent_id)
    if q:
        like = f"%{q}%"
        query = query.where(Protocolos.title.ilike(like) | Protocolos.summary.ilike(like))
    if date_from:
        try:
            query = query.where(Protocolos.created_at >= datetime.fromisoformat(date_from))
        except ValueError:
            pass
    if date_to:
        try:
            query = query.where(Protocolos.created_at <= datetime.fromisoformat(date_to))
        except ValueError:
            pass

    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar() or 0

    if sort.startswith("-"):
        field = sort[1:]
        if hasattr(Protocolos, field):
            query = query.order_by(getattr(Protocolos, field).desc())
    elif hasattr(Protocolos, sort):
        query = query.order_by(getattr(Protocolos, sort).asc())

    query = query.offset(skip).limit(limit)
    items = (await db.execute(query)).scalars().all()
    counts = await _movement_counts(db, [p.id for p in items])

    return {
        "items": [serialize_protocolo(p, counts.get(p.id, 0)) for p in items],
        "total": total,
        "skip": skip,
        "limit": limit,
    }


@admin_router.post("/{protocolo_id}/movements")
async def create_movement(
    protocolo_id: int,
    data: MovementRequest,
    admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    """Lança uma movimentação. Data, hora e autor são registrados pelo sistema."""
    await _get_protocolo_or_404(protocolo_id, db)
    if not (data.description or "").strip():
        raise HTTPException(status_code=400, detail="Descreva a movimentação")

    movement = ProtocoloMovements(
        protocolo_id=protocolo_id,
        description=data.description.strip(),
        file_key=data.file_key or None,
        filename=data.filename or None,
        content_type=data.content_type or None,
        author=admin.name,
        author_id=admin.id,
    )
    db.add(movement)
    await db.commit()
    await db.refresh(movement)

    return {**serialize_movement(movement), "message": "Movimentação registrada com sucesso"}


@admin_router.delete("/{protocolo_id}/movements/{movement_id}")
async def delete_movement(
    protocolo_id: int,
    movement_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    movement = (
        await db.execute(
            select(ProtocoloMovements).where(
                ProtocoloMovements.id == movement_id,
                ProtocoloMovements.protocolo_id == protocolo_id,
            )
        )
    ).scalars().first()
    if not movement:
        raise HTTPException(status_code=404, detail="Movimentação não encontrada")
    await db.delete(movement)
    await db.commit()
    return {"message": "Movimentação excluída com sucesso"}


@admin_router.delete("/{protocolo_id}")
async def delete_protocolo(
    protocolo_id: int,
    _admin: Agents = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    protocolo = await _get_protocolo_or_404(protocolo_id, db)
    movements = (
        await db.execute(
            select(ProtocoloMovements).where(ProtocoloMovements.protocolo_id == protocolo_id)
        )
    ).scalars().all()
    for m in movements:
        await db.delete(m)
    await db.delete(protocolo)
    await db.commit()
    return {"message": "Protocolo excluído com sucesso"}
