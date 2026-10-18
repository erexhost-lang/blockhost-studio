from __future__ import annotations

import logging
import os
import smtplib
from email.message import EmailMessage

logger = logging.getLogger(__name__)

SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "")
# Credentials must come from the environment. Never ship a default password —
# a committed fallback becomes a live credential leak the moment it lands in git.
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM_EMAIL = os.getenv("SMTP_FROM_EMAIL", "")
SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "true").lower() in ("true", "1", "yes")


def send_email(*, to_email: str, subject: str, text_body: str) -> bool:
    from_email = SMTP_FROM_EMAIL or SMTP_USER
    if not SMTP_HOST or not from_email:
        logger.warning(
            "SMTP is not configured. Email to %s with subject %r:\n%s",
            to_email,
            subject,
            text_body,
        )
        return False

    message = EmailMessage()
    message["From"] = from_email
    message["To"] = to_email
    message["Subject"] = subject
    message.set_content(text_body)

    try:
        with smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=12) as smtp:
            if SMTP_USE_TLS:
                smtp.starttls()
            if SMTP_USER and SMTP_PASSWORD:
                smtp.login(SMTP_USER, SMTP_PASSWORD)
            smtp.send_message(message)
        logger.info("Verification email successfully sent to %s", to_email)
        return True
    except Exception as exc:
        logger.error("Failed to send verification email to %s: %s", to_email, exc)
        print(f"[EMAIL SERVICE] (Fallback for dev) Verification code for {to_email} with subject '{subject}':\n{text_body}")
        return False


def send_verification_email(*, to_email: str, name: str, otp: str) -> bool:
    body = (
        f"Hi {name},\n\n"
        "Use this 6-digit verification code to complete your Blockhost account verification:\n\n"
        f"    {otp}\n\n"
        "This code will expire in 24 hours.\n\n"
        "If you did not create or access a Blockhost account, you can safely ignore this email.\n"
    )
    return send_email(
        to_email=to_email,
        subject="Verify your Blockhost account",
        text_body=body,
    )
