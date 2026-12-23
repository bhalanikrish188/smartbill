import smtplib
from email.message import EmailMessage
from pathlib import Path
from flask import current_app


def is_smtp_configured() -> bool:
    cfg = current_app.config
    return bool(cfg.get("MAIL_SERVER") and cfg.get("MAIL_USERNAME") and cfg.get("MAIL_PASSWORD"))


def send_email_verification(recipient_email: str, verification_url: str) -> tuple[bool, str]:
    recipient_email = (recipient_email or "").strip()
    if not recipient_email or "@" not in recipient_email:
        return False, "A valid recipient email address is required."
    if not is_smtp_configured():
        return False, "SMTP email server is not configured."

    cfg = current_app.config
    msg = EmailMessage()
    msg["Subject"] = "Verify your SmartBill email address"
    msg["From"] = cfg.get("MAIL_DEFAULT_SENDER") or cfg["MAIL_USERNAME"]
    msg["To"] = recipient_email
    msg.set_content(
        "Verify your SmartBill email address using this link within 60 minutes:\n\n"
        f"{verification_url}\n\n"
        "If you did not create this account, ignore this email."
    )
    try:
        if cfg.get("MAIL_USE_SSL"):
            with smtplib.SMTP_SSL(
                cfg["MAIL_SERVER"], int(cfg.get("MAIL_PORT", 465)), timeout=15
            ) as smtp:
                smtp.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(
                cfg["MAIL_SERVER"], int(cfg.get("MAIL_PORT", 587)), timeout=15
            ) as smtp:
                if cfg.get("MAIL_USE_TLS"):
                    smtp.starttls()
                smtp.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
                smtp.send_message(msg)
        return True, "Email verification sent."
    except Exception as exc:
        return False, f"Email verification delivery failed: {type(exc).__name__}."


def send_invoice_email(
    recipient_email: str,
    subject: str,
    body_text: str,
    pdf_path: Path,
    attachment_name: str,
) -> tuple[bool, str]:
    """Send an invoice PDF via configured SMTP server. Never fakes delivery when unconfigured."""
    recipient_email = (recipient_email or "").strip()
    if not recipient_email or "@" not in recipient_email:
        return False, "A valid recipient email address is required."

    if not is_smtp_configured():
        return (
            False,
            "SMTP email server is not configured. Set MAIL_SERVER, MAIL_USERNAME, and MAIL_PASSWORD in .env.",
        )

    if not pdf_path.exists():
        return False, "Invoice PDF file could not be generated or found."

    cfg = current_app.config
    msg = EmailMessage()
    msg["Subject"] = subject.strip()
    msg["From"] = cfg.get("MAIL_DEFAULT_SENDER") or cfg["MAIL_USERNAME"]
    msg["To"] = recipient_email
    msg.set_content(body_text)

    pdf_bytes = pdf_path.read_bytes()
    msg.add_attachment(
        pdf_bytes,
        maintype="application",
        subtype="pdf",
        filename=attachment_name,
    )

    server_host = cfg["MAIL_SERVER"]
    port = int(cfg.get("MAIL_PORT", 587))
    use_ssl = bool(cfg.get("MAIL_USE_SSL", False))
    use_tls = bool(cfg.get("MAIL_USE_TLS", True))

    try:
        if use_ssl:
            with smtplib.SMTP_SSL(server_host, port, timeout=15) as smtp:
                smtp.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
                smtp.send_message(msg)
        else:
            with smtplib.SMTP(server_host, port, timeout=15) as smtp:
                if use_tls:
                    smtp.starttls()
                smtp.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
                smtp.send_message(msg)
        return True, f"Invoice emailed successfully to {recipient_email}."
    except Exception as exc:
        return False, f"SMTP delivery failed: {exc}"
