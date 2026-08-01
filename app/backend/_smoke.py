"""End-to-end smoke test.

Runs the real migrations against a throwaway SQLite database, seeds it, then
drives the actual HTTP API to check the whole flow: login, demand creation with
subcategory, automatic task assignment, the responsible resolving the task,
attachments, manual assignment, permissions and the Excel export.

    python _smoke.py
"""

import asyncio
import os
import pathlib

DB_FILE = pathlib.Path("./smoke_test.db")
DB_FILE.unlink(missing_ok=True)
DB_FILE.touch()

os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./smoke_test.db")
os.environ.setdefault("UPLOADS_DIR", "./_uploads_smoke")
os.environ.setdefault("ADMIN_USERNAME", "Gabinete Itinerante")
os.environ.setdefault("ADMIN_PASSWORD", "Haz021@@gabinete")
os.environ.setdefault("ADRIANA_EMAIL", "adriana.costa@exemplo.com")
# Notifications stay off: the service logs the message instead of sending it.
os.environ.setdefault("NOTIFICATIONS_ENABLED", "false")

from scripts.db_upgrade import run_migrations

run_migrations()

import httpx  # noqa: E402
import main  # noqa: E402,F401
from core.database import db_manager  # noqa: E402
from core.security import verify_password  # noqa: E402
from models.agents import Agents  # noqa: E402
from models.areas import Areas, Subareas  # noqa: E402
from services.database import initialize_database  # noqa: E402
from services.seed import initialize_seed  # noqa: E402
from sqlalchemy import func, select  # noqa: E402

FAILURES = []


def check(label, condition, detail=""):
    status = "OK  " if condition else "FALHA"
    print(f"  [{status}] {label}" + (f" — {detail}" if detail and not condition else ""))
    if not condition:
        FAILURES.append(label)


async def run():
    await initialize_database()
    await initialize_seed()

    print("\n== Seed ==")
    async with db_manager.async_session_maker() as db:
        agents = (await db.execute(select(func.count(Agents.id)))).scalar()
        areas = (await db.execute(select(func.count(Areas.id)))).scalar()
        subareas = (await db.execute(select(func.count(Subareas.id)))).scalar()
        admin = (await db.execute(select(Agents).where(Agents.role == "admin"))).scalars().first()
        fabio = (
            await db.execute(select(Agents).where(Agents.username == "fabio.garcia"))
        ).scalars().first()
        adriana = (
            await db.execute(select(Agents).where(Agents.username == "adriana.costa"))
        ).scalars().first()

        check("20 usuários (admin + 19)", agents == 20, f"got {agents}")
        check("12 categorias", areas == 12, f"got {areas}")
        check("43 subcategorias", subareas == 43, f"got {subareas}")
        check("senha do admin confere", bool(admin) and verify_password("Haz021@@gabinete", admin.password_hash))
        check("senha do fabio.garcia confere", bool(fabio) and verify_password("8089", fabio.password_hash))
        check("adriana.costa existe", adriana is not None)
        check("adriana.costa tem notify_all", bool(adriana) and bool(adriana.notify_all))
        check(
            "adriana.costa recebeu o e-mail do ADRIANA_EMAIL",
            bool(adriana) and adriana.email == "adriana.costa@exemplo.com",
            f"got {adriana.email if adriana else None}",
        )

    transport = httpx.ASGITransport(app=main.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://smoke") as c:

        async def login(username, password):
            r = await c.post("/api/v1/auth/login", json={"username": username, "password": password})
            return r

        def auth(token):
            return {"Authorization": f"Bearer {token}"}

        print("\n== Autenticação ==")
        r = await login("Gabinete Itinerante", "Haz021@@gabinete")
        check("login do admin", r.status_code == 200, r.text[:200])
        admin_token = r.json()["token"]

        r = await login("fabio.garcia", "8089")
        check("login de agente", r.status_code == 200, r.text[:200])
        fabio_token = r.json()["token"]
        fabio_id = r.json()["id"]

        r = await login("Adriana.Costa", "6284")
        check("login case-insensitive (Adriana.Costa)", r.status_code == 200, r.text[:200])

        r = await login("fabio.garcia", "0000")
        check("senha errada devolve 401", r.status_code == 401, str(r.status_code))

        r = await login("felipe.dias", "7191")
        felipe_token = r.json()["token"]
        felipe_id = r.json()["id"]

        r = await login("patrick.gomes", "5124")
        patrick_token = r.json()["token"]
        patrick_id = r.json()["id"]

        print("\n== Taxonomia de dois níveis ==")
        r = await c.get("/api/v1/areas", headers=auth(fabio_token))
        check("GET /areas autenticado", r.status_code == 200, r.text[:200])
        items = r.json()["items"]
        saude = next((a for a in items if a["name"] == "Saúde"), None)
        check("categoria Saúde presente", saude is not None)
        check("Saúde traz subcategorias aninhadas", bool(saude and saude.get("subareas")))
        remedio = next((s for s in saude["subareas"] if s["name"].startswith("Remédio")), None)
        check("subcategoria 'Remédio / medicamento' presente", remedio is not None)

        print("\n== Responsabilidade por subcategoria ==")
        r = await c.post(
            f"/api/v1/admin/subareas/{remedio['id']}/members",
            json={"agent_id": patrick_id},
            headers=auth(admin_token),
        )
        check("admin vincula patrick à subcategoria", r.status_code == 200, r.text[:200])

        print("\n== Criação de demanda ==")
        payload = {
            "requester_name": "Maria Souza",
            "requester_phone": "11999998888",
            "cep": "01001-000",
            "address": "Praça da Sé",
            "neighborhood": "Sé",
            "district": "1",
            "description": "Precisa de medicamento de uso contínuo",
            "area_id": saude["id"],
            "subarea_id": remedio["id"],
            "demand_same_address": True,
        }
        r = await c.post("/api/v1/demands/create", json=payload, headers=auth(fabio_token))
        check("agente cria demanda com subcategoria", r.status_code == 200, r.text[:300])
        demand_id = r.json()["id"]
        check("snapshot da subcategoria gravado", r.json().get("subarea_name", "").startswith("Remédio"))

        r = await c.post(
            "/api/v1/demands/create",
            json={**payload, "subarea_id": None},
            headers=auth(fabio_token),
        )
        check("subcategoria obrigatória quando a categoria tem uma", r.status_code == 400, str(r.status_code))

        print("\n== Atribuição automática ==")
        r = await c.get("/api/v1/tasks/my", headers=auth(patrick_token))
        task_ids = [t["id"] for t in r.json()["items"]]
        check("tarefa cai para o responsável da subcategoria", demand_id in task_ids, str(task_ids))
        check("contadores presentes", "counters" in r.json())

        r = await c.get("/api/v1/tasks/my", headers=auth(felipe_token))
        check("usuário sem vínculo não vê a tarefa", demand_id not in [t["id"] for t in r.json()["items"]])

        print("\n== Responsável altera status e dá feedback ==")
        r = await c.get(f"/api/v1/demands/{demand_id}", headers=auth(patrick_token))
        check("responsável pode ver a demanda", r.status_code == 200, r.text[:200])
        check("responsável recebe can_edit", r.json().get("can_edit") is True)

        r = await c.put(
            f"/api/v1/demands/{demand_id}/status",
            json={"status": "em_andamento", "feedback": "Encaminhado à Secretaria de Saúde"},
            headers=auth(patrick_token),
        )
        check("responsável altera status", r.status_code == 200, r.text[:200])
        check("status atualizado", r.json().get("status") == "em_andamento")

        r = await c.put(
            f"/api/v1/demands/{demand_id}/status",
            json={"status": "recusada"},
            headers=auth(patrick_token),
        )
        check("recusa sem motivo é bloqueada", r.status_code == 400, str(r.status_code))

        r = await c.put(
            f"/api/v1/demands/{demand_id}/status",
            json={"status": "concluida"},
            headers=auth(felipe_token),
        )
        check("não responsável não altera status", r.status_code == 403, str(r.status_code))

        print("\n== Anexos ==")
        r = await c.post(
            "/api/v1/files",
            files={"file": ("depois.png", b"\x89PNG\r\n\x1a\nfake", "image/png")},
            headers=auth(patrick_token),
        )
        check("upload de arquivo", r.status_code == 200, r.text[:200])
        file_key = r.json()["key"]

        r = await c.post(
            f"/api/v1/demands/{demand_id}/attachments",
            json={"file_key": file_key, "filename": "depois.png", "content_type": "image/png"},
            headers=auth(patrick_token),
        )
        check("responsável anexa arquivo", r.status_code == 200, r.text[:200])
        attachment_id = r.json()["id"]

        r = await c.get(f"/api/v1/demands/{demand_id}/history", headers=auth(fabio_token))
        hist = r.json()
        check("histórico traz anexos", len(hist.get("attachments", [])) == 1)
        check("histórico traz feedbacks", len(hist.get("feedbacks", [])) == 1)
        check("histórico traz mudanças de status", len(hist.get("status_history", [])) == 2)

        r = await c.delete(
            f"/api/v1/demands/{demand_id}/attachments/{attachment_id}", headers=auth(admin_token)
        )
        check("admin remove anexo", r.status_code == 200, r.text[:200])

        print("\n== Atribuição manual ==")
        r = await c.post(
            f"/api/v1/admin/demands/{demand_id}/assignees",
            json={"agent_id": felipe_id},
            headers=auth(admin_token),
        )
        check("admin atribui manualmente", r.status_code == 200, r.text[:200])

        r = await c.get("/api/v1/tasks/my", headers=auth(felipe_token))
        check(
            "tarefa aparece para o atribuído manualmente",
            demand_id in [t["id"] for t in r.json()["items"]],
        )

        r = await c.get(f"/api/v1/admin/demands/{demand_id}/assignees", headers=auth(admin_token))
        names = {i["username"]: i for i in r.json()["items"]}
        check("lista de responsáveis traz o automático", "patrick.gomes" in names)
        check("lista de responsáveis traz o manual", "felipe.dias" in names)
        check("marca origem manual", names.get("felipe.dias", {}).get("manual") is True)
        check("explica a origem automática", bool(names.get("patrick.gomes", {}).get("reasons")))

        r = await c.delete(
            f"/api/v1/admin/demands/{demand_id}/assignees/{felipe_id}", headers=auth(admin_token)
        )
        check("admin remove atribuição manual", r.status_code == 200, r.text[:200])

        print("\n== Cadastro de usuário e e-mail ==")
        r = await c.put(
            f"/api/v1/admin/agents/{patrick_id}",
            json={"email": "patrick@exemplo.com", "notify_all": False},
            headers=auth(admin_token),
        )
        check("admin edita e-mail do agente", r.status_code == 200, r.text[:200])
        check("e-mail salvo", r.json().get("email") == "patrick@exemplo.com")

        r = await c.put(
            f"/api/v1/admin/agents/{patrick_id}",
            json={"email": "sem-arroba"},
            headers=auth(admin_token),
        )
        check("e-mail inválido é rejeitado", r.status_code == 400, str(r.status_code))

        r = await c.put(
            f"/api/v1/admin/agents/{patrick_id}",
            json={"email": "x@y.com"},
            headers=auth(fabio_token),
        )
        check("agente não edita cadastro de ninguém", r.status_code == 403, str(r.status_code))

        print("\n== Painel do administrador ==")
        r = await c.get("/api/v1/admin/demands", headers=auth(admin_token))
        check("admin lista todas as demandas", r.status_code == 200 and r.json()["total"] >= 1)

        r = await c.get(
            f"/api/v1/admin/demands?subarea_id={remedio['id']}", headers=auth(admin_token)
        )
        check("filtro por subcategoria", r.status_code == 200 and r.json()["total"] == 1, r.text[:200])

        r = await c.get("/api/v1/admin/demands?district=1", headers=auth(admin_token))
        check("filtro por distrito", r.status_code == 200 and r.json()["total"] >= 1, r.text[:200])

        r = await c.get("/api/v1/admin/demands?district=4", headers=auth(admin_token))
        check("filtro por distrito sem resultados", r.json()["total"] == 0, r.text[:200])

        r = await c.get("/api/v1/admin/demands", headers=auth(fabio_token))
        check("agente não acessa o painel admin", r.status_code == 403, str(r.status_code))

        r = await c.get("/api/v1/admin/stats", headers=auth(admin_token))
        check("stats trazem by_subarea", "by_subarea" in r.json())

        r = await c.get(f"/api/v1/admin/agents/{patrick_id}/profile", headers=auth(admin_token))
        prof = r.json()
        check("perfil traz subcategorias do usuário", len(prof.get("subareas", [])) == 1)
        check("perfil traz as tarefas", len(prof.get("tasks", [])) >= 1)

        r = await c.get("/api/v1/admin/export.xlsx", headers=auth(admin_token))
        check("export xlsx responde", r.status_code == 200, str(r.status_code))
        check("export é um arquivo xlsx", r.content[:2] == b"PK", str(r.content[:8]))
        check("export não é vazio", len(r.content) > 4000, str(len(r.content)))

        print("\n== Currículos ==")
        r = await c.post(
            "/api/v1/files/pdf",
            files={"file": ("curriculo.pdf", b"%PDF-1.4 fake", "application/pdf")},
            headers=auth(fabio_token),
        )
        check("upload de PDF", r.status_code == 200, r.text[:200])
        pdf_key = r.json()["key"]

        r = await c.post(
            "/api/v1/files/pdf",
            files={"file": ("foto.png", b"\x89PNG\r\n\x1a\nfake", "image/png")},
            headers=auth(fabio_token),
        )
        check("upload de não-PDF é rejeitado", r.status_code == 400, str(r.status_code))

        r = await c.post(
            "/api/v1/files/pdf",
            files={"file": ("grande.pdf", b"x" * (5 * 1024 * 1024 + 1), "application/pdf")},
            headers=auth(fabio_token),
        )
        check("PDF acima de 5MB é rejeitado", r.status_code == 400, str(r.status_code))

        r = await c.post(
            "/api/v1/curriculos",
            json={
                "full_name": "João da Silva",
                "birth_date": "1990-05-20",
                "address": "Rua A, 100",
                "neighborhood": "Centro",
                "profession": "Pedreiro",
                "education": "superior",
                "passaporte_universitario": True,
                "file_key": pdf_key,
                "filename": "curriculo.pdf",
                "content_type": "application/pdf",
                "referred_by": "Dona Maria",
            },
            headers=auth(fabio_token),
        )
        check("agente cadastra currículo", r.status_code == 200, r.text[:300])
        curriculo_id = r.json()["id"]
        check("status inicial é aguardando_vaga", r.json().get("status") == "aguardando_vaga")

        r = await c.post(
            "/api/v1/curriculos",
            json={"full_name": "Ana Lima", "education": "medio", "passaporte_tecnico": True},
            headers=auth(felipe_token),
        )
        check("currículo sem anexo é aceito", r.status_code == 200, r.text[:300])
        curriculo_sem_pdf = r.json()["id"]

        r = await c.get(f"/api/v1/curriculos/{curriculo_sem_pdf}", headers=auth(felipe_token))
        check(
            "passaporte fora da escolaridade é descartado",
            r.json().get("passaporte_tecnico") is False,
            r.text[:200],
        )
        check("sem anexo marca has_pdf false", r.json().get("has_pdf") is False)

        r = await c.post(
            "/api/v1/curriculos",
            json={"full_name": "Zé", "education": "doutorado"},
            headers=auth(fabio_token),
        )
        check("escolaridade inválida é rejeitada", r.status_code == 400, str(r.status_code))

        r = await c.get("/api/v1/curriculos/my", headers=auth(fabio_token))
        check("agente vê só os currículos que cadastrou", r.json()["total"] == 1, r.text[:200])

        r = await c.get(f"/api/v1/curriculos/{curriculo_id}", headers=auth(felipe_token))
        check("agente não vê currículo de outro", r.status_code == 403, str(r.status_code))

        r = await c.get("/api/v1/admin/curriculos", headers=auth(admin_token))
        check("admin lista todos os currículos", r.json()["total"] == 2, r.text[:200])
        check(
            "contadores por status",
            r.json()["counters"]["aguardando_vaga"] == 2,
            str(r.json().get("counters")),
        )

        r = await c.get("/api/v1/admin/curriculos?has_pdf=true", headers=auth(admin_token))
        check("filtro com PDF anexado", r.json()["total"] == 1, r.text[:200])

        r = await c.get(
            "/api/v1/admin/curriculos?education=superior&passaporte_universitario=true",
            headers=auth(admin_token),
        )
        check("filtro por escolaridade e passaporte", r.json()["total"] == 1, r.text[:200])

        r = await c.get("/api/v1/admin/curriculos?neighborhood=Centro", headers=auth(admin_token))
        check("filtro por bairro", r.json()["total"] == 1, r.text[:200])

        r = await c.get("/api/v1/admin/curriculos/facets", headers=auth(admin_token))
        check("facets trazem profissões", "Pedreiro" in r.json()["professions"], r.text[:200])
        check("facets trazem bairros", "Centro" in r.json()["neighborhoods"], r.text[:200])

        r = await c.put(
            f"/api/v1/admin/curriculos/{curriculo_id}/status",
            json={"status": "trabalhando"},
            headers=auth(admin_token),
        )
        check("admin muda status do currículo", r.status_code == 200, r.text[:200])

        r = await c.put(
            f"/api/v1/admin/curriculos/{curriculo_id}/status",
            json={"status": "demitido"},
            headers=auth(admin_token),
        )
        check("admin registra demissão", r.json().get("status") == "demitido", r.text[:200])

        r = await c.put(
            f"/api/v1/admin/curriculos/{curriculo_id}/status",
            json={"status": "empregado"},
            headers=auth(admin_token),
        )
        check("status de currículo inválido é rejeitado", r.status_code == 400, str(r.status_code))

        r = await c.put(
            f"/api/v1/admin/curriculos/{curriculo_id}/status",
            json={"status": "trabalhando"},
            headers=auth(fabio_token),
        )
        check("agente não muda status de currículo", r.status_code == 403, str(r.status_code))

        r = await c.get(f"/api/v1/curriculos/{curriculo_id}/history", headers=auth(fabio_token))
        check(
            "histórico do currículo tem 3 registros",
            len(r.json()["status_history"]) == 3,
            r.text[:300],
        )

        r = await c.get(f"/api/v1/curriculos/{curriculo_id}", headers=auth(fabio_token))
        check("agente enxerga o status atualizado", r.json().get("status") == "demitido")

        r = await c.get("/api/v1/admin/curriculos/export.xlsx", headers=auth(admin_token))
        check("export de currículos responde", r.status_code == 200, str(r.status_code))
        check("export de currículos é xlsx", r.content[:2] == b"PK", str(r.content[:8]))

        print("\n== Protocolos ==")
        r = await c.post(
            "/api/v1/protocolos",
            json={
                "title": "Requerimento de iluminação pública",
                "summary": "Solicita a instalação de luminárias na Rua A.",
                "file_key": pdf_key,
                "filename": "protocolo.pdf",
                "content_type": "application/pdf",
            },
            headers=auth(fabio_token),
        )
        check("agente cadastra protocolo", r.status_code == 200, r.text[:300])
        protocolo_id = r.json()["id"]

        r = await c.post(
            "/api/v1/protocolos",
            json={"title": "Sem ementa", "summary": "  "},
            headers=auth(fabio_token),
        )
        check("ementa vazia é rejeitada", r.status_code == 400, str(r.status_code))

        r = await c.post(
            f"/api/v1/admin/protocolos/{protocolo_id}/movements",
            json={"description": "Protocolado na Câmara sob o nº 123/2026"},
            headers=auth(admin_token),
        )
        check("admin lança movimentação", r.status_code == 200, r.text[:300])
        movement_id = r.json()["id"]
        check("movimentação registra o autor", r.json().get("author") == "Gabinete Itinerante")

        r = await c.post(
            f"/api/v1/admin/protocolos/{protocolo_id}/movements",
            json={
                "description": "Parecer favorável da comissão",
                "file_key": pdf_key,
                "filename": "parecer.pdf",
                "content_type": "application/pdf",
            },
            headers=auth(admin_token),
        )
        check("movimentação com PDF", r.json().get("file_url", "").endswith(pdf_key), r.text[:200])

        r = await c.post(
            f"/api/v1/admin/protocolos/{protocolo_id}/movements",
            json={"description": "Tentativa do agente"},
            headers=auth(fabio_token),
        )
        check("agente não lança movimentação", r.status_code == 403, str(r.status_code))

        r = await c.get(f"/api/v1/protocolos/{protocolo_id}/movements", headers=auth(fabio_token))
        check("agente lê a movimentação", r.json()["total"] == 2, r.text[:300])

        r = await c.get(f"/api/v1/protocolos/{protocolo_id}/movements", headers=auth(felipe_token))
        check("agente de fora não lê o protocolo", r.status_code == 403, str(r.status_code))

        r = await c.get("/api/v1/protocolos/my", headers=auth(fabio_token))
        check("agente vê os próprios protocolos", r.json()["total"] == 1, r.text[:200])
        check("contagem de movimentações na lista", r.json()["items"][0]["movements_count"] == 2)

        r = await c.get("/api/v1/admin/protocolos?q=iluminação", headers=auth(admin_token))
        check("admin busca protocolo por texto", r.json()["total"] == 1, r.text[:200])

        r = await c.delete(
            f"/api/v1/admin/protocolos/{protocolo_id}/movements/{movement_id}",
            headers=auth(admin_token),
        )
        check("admin remove movimentação", r.status_code == 200, r.text[:200])

        print("\n== Isolamento entre usuários ==")
        r = await c.get(f"/api/v1/demands/{demand_id}", headers=auth(felipe_token))
        check("usuário sem vínculo recebe 403 na demanda", r.status_code == 403, str(r.status_code))

        r = await c.get("/api/v1/demands/my", headers=auth(felipe_token))
        check("'Minhas Demandas' só traz as próprias", r.json()["total"] == 0, r.text[:200])

        r = await c.get("/api/v1/demands/my")
        check("sem token recebe 401/403", r.status_code in (401, 403), str(r.status_code))

    print("\n" + "=" * 50)
    if FAILURES:
        print(f"SMOKE FALHOU — {len(FAILURES)} verificação(ões):")
        for f in FAILURES:
            print(f"  - {f}")
        raise SystemExit(1)
    print("SMOKE OK — todas as verificações passaram")


asyncio.run(run())
