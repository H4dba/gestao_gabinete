import logging
import os
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse

from dependencies.session_auth import get_current_agent
from models.agents import Agents

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/files", tags=["files"])

UPLOADS_DIR = Path(os.environ.get("UPLOADS_DIR", "uploads")).resolve()
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic"}
MAX_BYTES = 12 * 1024 * 1024  # 12 MB


@router.post("")
async def upload_file(
    file: UploadFile = File(...),
    _agent: Agents = Depends(get_current_agent),
):
    """Upload a photo to the local volume. Returns a random key (filename)."""
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(status_code=400, detail="Tipo de arquivo não permitido")

    content = await file.read()
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=400, detail="Arquivo muito grande (máx. 12MB)")

    key = f"{uuid.uuid4().hex}{ext}"
    dest = UPLOADS_DIR / key
    with open(dest, "wb") as fh:
        fh.write(content)

    return {"key": key, "url": f"/api/v1/files/{key}"}


@router.get("/{key}")
async def get_file(key: str):
    """Serve an uploaded file. Public (keys are unguessable UUIDs) so that
    <img> tags work without an auth header."""
    # Prevent path traversal
    safe = Path(key).name
    if safe != key:
        raise HTTPException(status_code=400, detail="Chave inválida")
    path = UPLOADS_DIR / safe
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=404, detail="Arquivo não encontrado")
    return FileResponse(path)
