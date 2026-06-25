"""Seed initial data: admin user, pre-registered agents and areas.

Idempotent — safe to run on every startup. Existing rows are left untouched.
"""
import logging
import os

from sqlalchemy import func, select

from core.database import db_manager
from core.security import hash_password
from models.agents import Agents
from models.areas import Areas

logger = logging.getLogger(__name__)

# (name, username, pin)
PRE_REGISTERED_AGENTS = [
    ("Fabio Magalhaes Garcia", "fabio.garcia", "8089"),
    ("Felipe Vieira Dias", "felipe.dias", "7191"),
    ("Fernanda Cristina Santos Crocamo", "fernanda.crocamo", "9478"),
    ("Isabela Silva dos Santos", "isabela.santos", "3588"),
    ("Patrick Glayton da Silva Gomes", "patrick.gomes", "5124"),
    ("Roberto Nogueira Braga", "roberto.braga", "4976"),
    ("Derly Mail Jose da Costa", "derly.costa", "7905"),
    ("Mara Dalila Marins da Silva", "mara.silva", "1636"),
    ("Waldeci Teixeira da Silva", "waldeci.silva", "4743"),
    ("Ocimar Monteiro da Silva", "ocimar.silva", "2027"),
    ("Nivea Maria Morais de Mendonca", "nivea.mendonca", "3795"),
    ("Alexandra Figueira", "alexandra.figueira", "1710"),
    ("Renan Rosa Sarlo", "renan.sarlo", "7662"),
    ("Thiago Alexandre", "thiago.alexandre", "7873"),
    ("Lão Goes", "lao.goes", "2952"),
    ("Reinaldo Gulias", "reinaldo.gulias", "5331"),
    ("Carolina Candido", "carolina.candido", "4030"),
    ("Balbino", "balbino", "5199"),
]

DEFAULT_AREAS = [
    "Infraestrutura urbana",
    "Saúde",
    "Transporte",
    "Educação",
    "Assistência social",
    "Segurança pública",
    "Meio ambiente e zeladoria",
    "Emprego e renda",
    "Documentação e atendimento",
    "Atuação legislativa",
    "Outros",
    "Agendar reunião com a vereadora",
]


async def initialize_seed():
    if "MGX_IGNORE_INIT_SEED" in os.environ:
        logger.info("Ignore seed initialization")
        return
    if not db_manager.async_session_maker:
        logger.warning("DB not ready; skipping seed")
        return

    admin_username = os.environ.get("ADMIN_USERNAME", "Gabinete Itinerante")
    admin_password = os.environ.get("ADMIN_PASSWORD", "Haz021@@gabinete")

    async with db_manager.async_session_maker() as db:
        # Admin
        existing_admin = await db.execute(select(Agents).where(Agents.username == admin_username))
        if not existing_admin.scalars().first():
            db.add(
                Agents(
                    name="Gabinete Itinerante",
                    username=admin_username,
                    pin=None,
                    password_hash=hash_password(admin_password),
                    role="admin",
                )
            )
            logger.info("Seeded admin user")

        # Agents
        for name, username, pin in PRE_REGISTERED_AGENTS:
            existing = await db.execute(select(Agents).where(Agents.username == username))
            if existing.scalars().first():
                continue
            db.add(
                Agents(
                    name=name,
                    username=username,
                    pin=pin,
                    password_hash=hash_password(pin),
                    role="agent",
                )
            )

        # Areas (only if table is empty)
        area_count = (await db.execute(select(func.count(Areas.id)))).scalar() or 0
        if area_count == 0:
            for area_name in DEFAULT_AREAS:
                db.add(Areas(name=area_name, active=True))
            logger.info("Seeded default areas")

        await db.commit()
    logger.info("Seed initialization complete")
