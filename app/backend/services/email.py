"""Plain SMTP e-mail sending.

Configured entirely by environment variables so no credential lives in the repo:

    NOTIFICATIONS_ENABLED   "true" to actually send (default: false)
    SMTP_HOST / SMTP_PORT   server (port defaults to 587)
    SMTP_USER / SMTP_PASSWORD
    SMTP_STARTTLS           "true" (default) — set false for port 465/SSL or a
                            local relay without TLS
    SMTP_SSL                "true" to connect with implicit SSL (port 465)
    SMTP_FROM               From header, e.g. "Painel do Mandato <nao-responda@dominio>"

Sending is best-effort: when disabled or misconfigured the message is only
logged. Failures never propagate — a broken mail server must not stop a demand
from being saved.
"""

import asyncio
import logging
import os
import smtplib
from email.message import EmailMessage
from typing import List, Sequence

logger = logging.getLogger(__name__)

DEFAULT_FROM = "Painel do Mandato <nao-responda@gabineteitinerante.local>"


def _flag(name: str, default: bool = False) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")


def notifications_enabled() -> bool:
    return _flag("NOTIFICATIONS_ENABLED", False) and bool(os.environ.get("SMTP_HOST"))


def _send_sync(to: Sequence[str], subject: str, body: str) -> None:
    host = os.environ.get("SMTP_HOST", "")
    port = int(os.environ.get("SMTP_PORT", "587") or 587)
    user = os.environ.get("SMTP_USER", "")
    password = os.environ.get("SMTP_PASSWORD", "")
    sender = os.environ.get("SMTP_FROM") or DEFAULT_FROM
    use_ssl = _flag("SMTP_SSL", False)
    use_starttls = _flag("SMTP_STARTTLS", True)

    message = EmailMessage()
    message["From"] = sender
    message["To"] = ", ".join(to)
    message["Subject"] = subject
    message.set_content(body)

    if use_ssl:
        client = smtplib.SMTP_SSL(host, port, timeout=20)
    else:
        client = smtplib.SMTP(host, port, timeout=20)
    try:
        client.ehlo()
        if use_starttls and not use_ssl:
            try:
                client.starttls()
                client.ehlo()
            except smtplib.SMTPNotSupportedError:
                logger.warning("SMTP server does not support STARTTLS; sending without it")
        if user:
            client.login(user, password)
        client.send_message(message)
    finally:
        try:
            client.quit()
        except Exception:
            client.close()


async def send_email(to: Sequence[str], subject: str, body: str) -> bool:
    """Send one message to a list of recipients. Returns True when it went out."""
    recipients: List[str] = [addr for addr in dict.fromkeys(a.strip() for a in to) if addr]
    if not recipients:
        return False

    if not notifications_enabled():
        logger.info(
            "[email desativado] Para: %s | Assunto: %s\n%s", ", ".join(recipients), subject, body
        )
        return False

    try:
        # smtplib is blocking; keep it off the event loop.
        await asyncio.to_thread(_send_sync, recipients, subject, body)
        logger.info("E-mail enviado para %s: %s", ", ".join(recipients), subject)
        return True
    except Exception as exc:
        logger.error("Falha ao enviar e-mail para %s (%s): %s", ", ".join(recipients), subject, exc)
        return False
