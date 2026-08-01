"""E-mail notifications for demand movements.

Recipients of every movement:
  * observers — users with notify_all set (adriana.costa is seeded this way);
  * the agent who created the demand;
  * the responsibles for the demand (category, subcategory or manual assignment).

Whoever performed the action is never notified about their own action.

Each entry point resolves recipients and renders the message *inside* the
request (while the DB session is alive) and hands the finished message to
FastAPI's BackgroundTasks, so the HTTP response never waits on SMTP.
"""

import logging
import os
from datetime import datetime, timezone
from typing import List, Optional, Set

from fastapi import BackgroundTasks
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from core.security import BRASILIA_TZ, status_label
from models.agents import Agents
from models.demands import Demands
from services.demand_helpers import responsible_agent_ids
from services.email import send_email

logger = logging.getLogger(__name__)

SUBJECT_PREFIX = "[Painel do Mandato]"


def _fmt_dt(dt: Optional[datetime]) -> str:
    if not dt:
        return ""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(BRASILIA_TZ).strftime("%d/%m/%Y às %H:%M")


def _taxonomy(demand: Demands) -> str:
    if demand.area_name and demand.subarea_name:
        return f"{demand.area_name} › {demand.subarea_name}"
    return demand.area_name or "Sem categoria"


def _demand_link(demand: Demands) -> str:
    base = (os.environ.get("APP_BASE_URL") or "").rstrip("/")
    if not base:
        return ""
    return f"\nVer demanda: {base}/admin/demand/{demand.id}"


def _summary(demand: Demands) -> str:
    """Short one-line subject of the demand, from its description."""
    text = " ".join((demand.description or "").split())
    return text[:80] + ("…" if len(text) > 80 else "")


def _context_block(demand: Demands) -> str:
    location = demand.address or ""
    if demand.demand_same_address is False and demand.demand_address:
        location = demand.demand_address
    parts = [
        f"Demanda #{demand.id}",
        f"Categoria: {_taxonomy(demand)}",
        f"Solicitante: {demand.requester_name}",
    ]
    if location:
        parts.append(f"Endereço: {location}")
    if demand.neighborhood:
        parts.append(f"Bairro: {demand.neighborhood}")
    parts.append(f"Status atual: {status_label(demand.status)}")
    parts.append(f"Registrada por {demand.agent_name} em {_fmt_dt(demand.created_at)}")
    return "\n".join(parts)


async def _recipients(
    db: AsyncSession,
    demand: Demands,
    actor_id: Optional[int],
    include_author: bool = True,
) -> List[str]:
    """E-mail addresses that should hear about this movement."""
    agent_ids: Set[int] = set()

    if include_author and demand.agent_id is not None:
        agent_ids.add(demand.agent_id)
    agent_ids.update(await responsible_agent_ids(db, demand))
    if actor_id is not None:
        agent_ids.discard(actor_id)

    conditions = [Agents.notify_all.is_(True)]
    if agent_ids:
        conditions.append(Agents.id.in_(agent_ids))

    rows = await db.execute(select(Agents.id, Agents.email).where(or_(*conditions)))

    emails: List[str] = []
    for agent_id, email in rows.all():
        if agent_id == actor_id:
            continue
        if email and email.strip():
            emails.append(email.strip())
    # dict.fromkeys keeps order and removes duplicates
    return list(dict.fromkeys(emails))


async def _dispatch(
    db: AsyncSession,
    background: BackgroundTasks,
    demand: Demands,
    actor_id: Optional[int],
    subject: str,
    body: str,
) -> None:
    try:
        to = await _recipients(db, demand, actor_id)
        if not to:
            return
        background.add_task(send_email, to, subject, body)
    except Exception as exc:
        # A notification problem must never break the operation that triggered it.
        logger.error("Falha ao preparar notificação da demanda %s: %s", demand.id, exc)


async def notify_demand_created(
    db: AsyncSession, background: BackgroundTasks, demand: Demands, actor: Agents
) -> None:
    subject = f"{SUBJECT_PREFIX} Nova demanda #{demand.id} — {_taxonomy(demand)}"
    body = (
        f'{actor.username} gerou uma nova demanda — "{_summary(demand)}"\n\n'
        f"{_context_block(demand)}"
        f"{_demand_link(demand)}"
    )
    await _dispatch(db, background, demand, actor.id, subject, body)


async def notify_status_changed(
    db: AsyncSession,
    background: BackgroundTasks,
    demand: Demands,
    actor: Agents,
    from_status: Optional[str],
    to_status: str,
) -> None:
    label = status_label(to_status)
    subject = f"{SUBJECT_PREFIX} Demanda #{demand.id} — status alterado para {label}"
    body = (
        f'{actor.username} alterou o status de uma demanda para: "{label}"\n'
        f"(status anterior: {status_label(from_status) or '—'})\n\n"
        f"{_context_block(demand)}"
        f"{_demand_link(demand)}"
    )
    await _dispatch(db, background, demand, actor.id, subject, body)


async def notify_feedback(
    db: AsyncSession, background: BackgroundTasks, demand: Demands, actor: Agents, message: str
) -> None:
    subject = f"{SUBJECT_PREFIX} Demanda #{demand.id} — novo feedback"
    body = (
        f"{actor.username} deixou um feedback em uma demanda:\n\n"
        f"{message}\n\n"
        f"{_context_block(demand)}"
        f"{_demand_link(demand)}"
    )
    await _dispatch(db, background, demand, actor.id, subject, body)


async def notify_attachment(
    db: AsyncSession, background: BackgroundTasks, demand: Demands, actor: Agents, filename: str
) -> None:
    subject = f"{SUBJECT_PREFIX} Demanda #{demand.id} — novo anexo"
    body = (
        f"{actor.username} anexou um arquivo em uma demanda: {filename or 'arquivo'}\n\n"
        f"{_context_block(demand)}"
        f"{_demand_link(demand)}"
    )
    await _dispatch(db, background, demand, actor.id, subject, body)
