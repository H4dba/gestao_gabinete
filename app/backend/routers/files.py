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

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".heic"}
DOCUMENT_EXT = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".csv", ".odt", ".ods"}
VIDEO_EXT = {".mp4", ".mov", ".webm", ".avi", ".mkv", ".m4v", ".3gp"}
ALLOWED_EXT = IMAGE_EXT | DOCUMENT_EXT | VIDEO_EXT
MAX_BYTES = 50 * 1024 * 1024  # 50 MB (allows short videos/documents)
MAX_PDF_BYTES = 5 * 1024 * 1024  # 5 MB (currículos e protocolos)


def _store(content: bytes, ext: str, file: UploadFile) -> dict:
    """Write the payload under a random key and describe it to the caller."""
    key = f"{uuid.uuid4().hex}{ext}"
    dest = UPLOADS_DIR / key
    with open(dest, "wb") as fh:
        fh.write(content)

    return {
        "key": key,
        "url": f"/api/v1/files/{key}",
        "filename": file.filename,
        "content_type": file.content_type,
    }


@router.post("")
async def upload_file(
    file: UploadFile = File(...),
    _agent: Agents = Depends(get_current_agent),
):
    """Upload a photo, document or video to the local volume. Returns a random key."""
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(status_code=400, detail="Tipo de arquivo não permitido")

    content = await file.read()
    if len(content) > MAX_BYTES:
        raise HTTPException(status_code=400, detail="Arquivo muito grande (máx. 50MB)")

    return _store(content, ext, file)


@router.post("/pdf")
async def upload_pdf(
    file: UploadFile = File(...),
    _agent: Agents = Depends(get_current_agent),
):
    """Upload restricted to PDFs up to 5 MB, used by currículos and protocolos.
    The frontend validates the same rules before uploading; this is the guard."""
    ext = Path(file.filename or "").suffix.lower()
    if ext != ".pdf":
        raise HTTPException(status_code=400, detail="Apenas arquivos PDF são permitidos")

    content = await file.read()
    if len(content) > MAX_PDF_BYTES:
        raise HTTPException(status_code=400, detail="Arquivo muito grande (máx. 5MB)")

    return _store(content, ext, file)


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
