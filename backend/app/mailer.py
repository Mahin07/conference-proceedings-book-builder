"""Outgoing email. Uses SMTP when configured; otherwise the message is only logged in development."""

from __future__ import annotations

import logging
import smtplib
from email.message import EmailMessage

from app.config import get_settings
from app.observability import mask_email

logger = logging.getLogger(__name__)


def send_email(to: str, subject: str, body: str) -> bool:
    """Send a plain-text email. Returns whether it was handed to an SMTP server."""
    settings = get_settings()
    if not settings.smtp_host:
        # No mail server configured. The body (which holds a one-time link) is logged only in development.
        if settings.app_environment == "development":
            logger.warning("Email not sent (SMTP_HOST is not set). To: %s | %s\n%s", to, subject, body)
        else:
            logger.error("Email to %s was not sent: SMTP_HOST is not configured.", mask_email(to))
        return False
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = to
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as smtp:
            if settings.smtp_use_tls:
                smtp.starttls()
            if settings.smtp_username:
                smtp.login(settings.smtp_username, settings.smtp_password)
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        logger.error("Email to %s could not be sent.", mask_email(to), exc_info=True)
        return False
    return True
