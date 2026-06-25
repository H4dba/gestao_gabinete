"""Password hashing and session token helpers for the custom auth system."""
import secrets

from passlib.context import CryptContext

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Demand status workflow
STATUS_ENVIADA = "enviada"
STATUS_RECEBIDA = "recebida"
STATUS_EM_ANDAMENTO = "em_andamento"
STATUS_CONCLUIDA = "concluida"
STATUS_RECUSADA = "recusada"

VALID_STATUSES = [
    STATUS_ENVIADA,
    STATUS_RECEBIDA,
    STATUS_EM_ANDAMENTO,
    STATUS_CONCLUIDA,
    STATUS_RECUSADA,
]

# Statuses that "freeze" the open-days counter
TERMINAL_STATUSES = {STATUS_CONCLUIDA, STATUS_RECUSADA}

# Login brute-force protection
MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 5
SESSION_TTL_DAYS = 30


def hash_password(raw: str) -> str:
    return pwd_context.hash(raw)


def verify_password(raw: str, hashed: str) -> bool:
    if not hashed:
        return False
    try:
        return pwd_context.verify(raw, hashed)
    except Exception:
        return False


def generate_token() -> str:
    return secrets.token_urlsafe(32)
