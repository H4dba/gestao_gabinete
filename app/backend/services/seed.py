"""Seed initial data: admin user, pre-registered agents and areas.

Idempotent — safe to run on every startup. Existing rows are left untouched.
"""
import logging
import os

from sqlalchemy import func, select

from core.database import db_manager
from core.security import hash_password
from models.agents import Agents
from models.areas import Areas, Subareas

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
    ("Adriana Costa", "adriana.costa", "6284"),
]

# Users that receive an e-mail for every movement in the system.
# The address itself is set by the admin panel (or by ADRIANA_EMAIL on first run).
NOTIFY_ALL_USERS = {
    "adriana.costa": "ADRIANA_EMAIL",
}

# Category -> subcategories. Seeded only when the subareas table is empty;
# categories are matched by name so existing installs keep their ids.
DEFAULT_TAXONOMY = [
    (
        "Infraestrutura urbana",
        [
            "Asfalto / pavimentação",
            "Tapa-buraco",
            "Iluminação pública",
            "Saneamento básico",
            "Drenagem / combate a enchentes",
            "Calçada e acessibilidade",
            "Sinalização de trânsito (faixa, lombada, semáforo)",
        ],
    ),
    (
        "Saúde",
        [
            "Consulta / exame",
            "Vaga em hospital",
            "Remédio / medicamento",
            "Ambulância / transporte de paciente (urgência)",
        ],
    ),
    (
        "Transporte",
        [
            "Solicitação de traslado para atendimento médico",
            "Linha de ônibus",
            "Ponto de parada",
            "Transporte público em geral",
        ],
    ),
    (
        "Educação",
        [
            "Vaga em escola / creche",
            "Reforma de escola",
            "Transporte escolar",
            "Auxílio na inscrição do Passaporte Universitário",
        ],
    ),
    (
        "Assistência social",
        [
            "Cesta básica",
            "Auxílio / benefício social",
            "Moradia / habitação",
            "Doação de móveis / roupas",
        ],
    ),
    (
        "Segurança pública",
        [
            "Totem de segurança",
            "Câmeras de monitoramento",
            "Iluminação para segurança",
            "Solicitar ronda da Guarda Municipal",
        ],
    ),
    (
        "Meio ambiente e zeladoria",
        [
            "Limpeza urbana / coleta de lixo",
            "Poda de árvore",
            "Praça e área de lazer",
            "Animais (castração / resgate)",
        ],
    ),
    (
        "Emprego e renda",
        [
            "Solicitação de emprego",
            "Qualificação profissional / curso",
        ],
    ),
    (
        "Documentação e atendimento",
        [
            "Solicitação de informação",
            "Emissão de documentos (RG, CPF, carteira de trabalho)",
        ],
    ),
    (
        "Atuação legislativa",
        [
            "Projeto de lei",
            "Indicação / requerimento",
            "Audiência pública",
            "Moção",
        ],
    ),
    (
        "Outros",
        ["Demandas que não se encaixam nas categorias acima"],
    ),
    (
        "Agendar reunião com a vereadora",
        [
            "Solicitação de reunião presencial",
            "Solicitação de reunião online",
            "Solicitação de visita da vereadora ao local",
        ],
    ),
]

DEFAULT_AREAS = [name for name, _ in DEFAULT_TAXONOMY]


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
            env_var = NOTIFY_ALL_USERS.get(username)
            db.add(
                Agents(
                    name=name,
                    username=username,
                    pin=pin,
                    password_hash=hash_password(pin),
                    role="agent",
                    email=(os.environ.get(env_var) or None) if env_var else None,
                    notify_all=bool(env_var),
                )
            )

        # Categories (only if table is empty)
        area_count = (await db.execute(select(func.count(Areas.id)))).scalar() or 0
        if area_count == 0:
            for area_name in DEFAULT_AREAS:
                db.add(Areas(name=area_name, active=True))
            logger.info("Seeded default categories")

        await db.commit()

        # Subcategories (only if table is empty). Categories are looked up by
        # name so installs that already had the 12 categories keep their ids.
        subarea_count = (await db.execute(select(func.count(Subareas.id)))).scalar() or 0
        if subarea_count == 0:
            areas_by_name = {
                a.name: a for a in (await db.execute(select(Areas))).scalars().all()
            }
            seeded = 0
            for area_name, subarea_names in DEFAULT_TAXONOMY:
                area = areas_by_name.get(area_name)
                if not area:
                    area = Areas(name=area_name, active=True)
                    db.add(area)
                    await db.flush()
                    areas_by_name[area_name] = area
                for sub_name in subarea_names:
                    db.add(Subareas(area_id=area.id, name=sub_name, active=True))
                    seeded += 1
            await db.commit()
            logger.info("Seeded %s default subcategories", seeded)

    logger.info("Seed initialization complete")
