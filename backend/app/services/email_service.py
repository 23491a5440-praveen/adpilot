"""Standard SMTP email delivery service for password recovery (zero paid APIs)."""

from email.message import EmailMessage
import logging
import smtplib
import ssl

from app.core.config import get_settings
from app.utils.exceptions import ServiceUnavailableError

logger = logging.getLogger(__name__)


def send_password_reset_email(
    *,
    recipient_email: str,
    recipient_name: str,
    reset_url: str,
    expires_minutes: int,
) -> None:
    """Send a password recovery email via configured SMTP server.

    Never logs passwords or raw reset links, and never pretends email was sent
    if SMTP is unconfigured or fails.
    """
    settings = get_settings()
    if not settings.is_smtp_configured:
        logger.error(
            "Password reset requested while SMTP is unconfigured "
            "(set SMTP_HOST and SMTP_FROM_EMAIL in .env)."
        )
        raise ServiceUnavailableError(
            "Password recovery email service is not configured. "
            "Please contact the administrator to configure SMTP settings."
        )

    msg = EmailMessage()
    msg["Subject"] = "AdPilot – Reset Your Password"
    msg["From"] = settings.SMTP_FROM_EMAIL.strip()
    msg["To"] = recipient_email
    msg.set_content(
        f"Hello {recipient_name},\n\n"
        "We received a request to reset your AdPilot workspace password.\n\n"
        f"Open the link below within {expires_minutes} minutes to set a new password:\n"
        f"{reset_url}\n\n"
        "If you did not request a password reset, you can safely ignore this email. "
        "Your existing password will remain unchanged.\n"
    )

    host = settings.SMTP_HOST.strip()
    port = int(settings.SMTP_PORT)
    context = ssl.create_default_context()

    try:
        if settings.SMTP_USE_SSL:
            with smtplib.SMTP_SSL(host, port, timeout=10, context=context) as server:
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=10) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls(context=context)
                if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                    server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
    except (smtplib.SMTPException, OSError) as exc:
        logger.warning(
            "SMTP delivery failed for password reset (%s).",
            type(exc).__name__,
        )
        raise ServiceUnavailableError(
            "Password recovery email service failed to deliver the message. "
            "Administrator should verify SMTP server configuration."
        ) from exc
