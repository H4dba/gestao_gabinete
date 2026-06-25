import asyncio
import os

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./smoke_test.db")
os.environ.setdefault("UPLOADS_DIR", "./_uploads_smoke")
os.environ.setdefault("ADMIN_USERNAME", "Gabinete Itinerante")
os.environ.setdefault("ADMIN_PASSWORD", "Haz021@@gabinete")

# Importing main wires up routers -> models (needed for create_all)
import main  # noqa: F401
from sqlalchemy import select, func
from core.database import db_manager
from services.database import initialize_database
from services.seed import initialize_seed
from models.agents import Agents
from models.areas import Areas
from core.security import verify_password


async def run():
    await initialize_database()
    await initialize_seed()
    async with db_manager.async_session_maker() as db:
        agents = (await db.execute(select(func.count(Agents.id)))).scalar()
        areas = (await db.execute(select(func.count(Areas.id)))).scalar()
        admin = (await db.execute(select(Agents).where(Agents.role == "admin"))).scalars().first()
        ok = verify_password("Haz021@@gabinete", admin.password_hash) if admin else False
        fabio = (await db.execute(select(Agents).where(Agents.username == "fabio.garcia"))).scalars().first()
        fabio_ok = verify_password("8089", fabio.password_hash) if fabio else False
        print(f"agents={agents} areas={areas} admin_login_ok={ok} fabio_login_ok={fabio_ok}")
        assert agents == 19, f"expected 19 agents, got {agents}"
        assert areas == 12, f"expected 12 areas, got {areas}"
        assert ok and fabio_ok, "password verification failed"
    # Count registered routes
    routes = []
    for r in main.app.routes:
        if hasattr(r, "path"):
            routes.append(r.path)
        elif hasattr(r, "original_router") and hasattr(r.original_router, "routes"):
            for sr in r.original_router.routes:
                if hasattr(sr, "path"):
                    routes.append(sr.path)
    expected = ["/api/v1/auth/login", "/api/v1/areas", "/api/v1/demands/my", "/api/v1/tasks/my", "/api/v1/admin/demands", "/api/v1/admin/export.xlsx", "/api/v1/files"]
    missing = [e for e in expected if e not in routes]
    print("missing_routes=", missing)
    assert not missing, f"missing routes: {missing}"
    print("SMOKE OK")


asyncio.run(run())
