from datetime import datetime
from pathlib import Path
from typing import Callable

import requests
from flask import current_app
from sqlalchemy import text

from extensions import db
from models.shop import IntegrationState, utcnow
from services.email_service import is_smtp_configured
from services.whatsapp_service import is_whatsapp_cloud_configured


def _database_test() -> tuple[bool, str]:
    if db.engine.dialect.name != "postgresql":
        return (
            False,
            "Supabase PostgreSQL is not configured; the current database is development-only.",
        )
    try:
        db.session.execute(text("SELECT 1")).scalar_one()
        return True, "Database connection verified."
    except Exception as exc:
        return False, f"Database connection failed: {type(exc).__name__}."


def _smtp_test() -> tuple[bool, str]:
    if not is_smtp_configured():
        return False, "SMTP credentials are not configured."
    import smtplib

    cfg = current_app.config
    try:
        if cfg.get("MAIL_USE_SSL"):
            smtp = smtplib.SMTP_SSL(
                cfg["MAIL_SERVER"], int(cfg.get("MAIL_PORT", 465)), timeout=15
            )
        else:
            smtp = smtplib.SMTP(
                cfg["MAIL_SERVER"], int(cfg.get("MAIL_PORT", 587)), timeout=15
            )
        with smtp:
            if cfg.get("MAIL_USE_TLS") and not cfg.get("MAIL_USE_SSL"):
                smtp.starttls()
            smtp.login(cfg["MAIL_USERNAME"], cfg["MAIL_PASSWORD"])
            smtp.noop()
        return True, "SMTP authentication verified."
    except Exception as exc:
        return False, f"SMTP authentication failed: {type(exc).__name__}."


def _twilio_test() -> tuple[bool, str]:
    cfg = current_app.config
    sid = cfg.get("TWILIO_ACCOUNT_SID", "")
    token = cfg.get("TWILIO_AUTH_TOKEN", "")
    if not sid or not token:
        return False, "Twilio Account SID or Auth Token is not configured."
    try:
        response = requests.get(
            f"https://api.twilio.com/2010-04-01/Accounts/{sid}.json",
            auth=(sid, token),
            timeout=15,
        )
        if response.status_code == 200:
            return True, "Twilio account authentication verified."
        if response.status_code in (401, 403):
            return False, "Twilio authentication was rejected."
        return False, f"Twilio test returned HTTP {response.status_code}."
    except requests.RequestException:
        return False, "Twilio network request failed."


def _whatsapp_test() -> tuple[bool, str]:
    if not is_whatsapp_cloud_configured():
        return False, "WhatsApp Cloud API credentials are not configured."
    cfg = current_app.config
    version = cfg.get("WHATSAPP_API_VERSION", "v21.0")
    phone_id = cfg["WHATSAPP_PHONE_NUMBER_ID"]
    token = cfg["WHATSAPP_ACCESS_TOKEN"]
    try:
        response = requests.get(
            f"https://graph.facebook.com/{version}/{phone_id}",
            headers={"Authorization": f"Bearer {token}"},
            timeout=15,
        )
        if response.status_code == 200:
            return True, "WhatsApp Cloud API authentication verified."
        if response.status_code in (401, 403):
            return False, "WhatsApp Cloud API authentication was rejected."
        return False, f"WhatsApp Cloud API test returned HTTP {response.status_code}."
    except requests.RequestException:
        return False, "WhatsApp Cloud API network request failed."


def _backup_test() -> tuple[bool, str]:
    key = current_app.config.get("BACKUP_ENCRYPTION_KEY", "")
    if not key:
        return False, "Backup encryption key is not configured."
    try:
        from cryptography.fernet import Fernet

        Fernet(key.encode("utf-8")).encrypt(b"smartbill-test")
        return True, "Backup encryption key verified."
    except Exception:
        return False, "Backup encryption key is invalid."


def _pdf_test() -> tuple[bool, str]:
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas

        return True, "ReportLab PDF generation library verified."
    except Exception:
        return False, "ReportLab PDF generation library is unavailable."


def _upi_test() -> tuple[bool, str]:
    from flask_login import current_user

    settings = current_user.shop.settings
    if not settings or not settings.upi_id:
        return False, "Shop UPI ID is not configured."
    return True, "Shop UPI ID is configured for local QR generation."


SERVICE_DEFINITIONS = [
    {
        "key": "database",
        "provider": "Supabase PostgreSQL",
        "plan": "Free tier available",
        "required_vars": ["DATABASE_URL"],
        "dashboard_url": "https://supabase.com/dashboard",
        "setup_url": "/settings/api-integrations#database",
        "test": _database_test,
    },
    {
        "key": "sms",
        "provider": "Twilio SMS",
        "plan": "Paid pay-as-you-go",
        "required_vars": [
            "TWILIO_ACCOUNT_SID",
            "TWILIO_AUTH_TOKEN",
            "TWILIO_FROM_NUMBER",
        ],
        "dashboard_url": "https://console.twilio.com/",
        "setup_url": "/settings/api-integrations#sms",
        "test": _twilio_test,
    },
    {
        "key": "smtp",
        "provider": "SMTP Email",
        "plan": "Free provider-dependent",
        "required_vars": ["MAIL_SERVER", "MAIL_USERNAME", "MAIL_PASSWORD"],
        "dashboard_url": "https://myaccount.google.com/apppasswords",
        "setup_url": "/settings/api-integrations#smtp",
        "test": _smtp_test,
    },
    {
        "key": "whatsapp",
        "provider": "Meta WhatsApp Cloud API",
        "plan": "Free tier / conversation pricing",
        "required_vars": [
            "WHATSAPP_API_ENABLED",
            "WHATSAPP_PHONE_NUMBER_ID",
            "WHATSAPP_ACCESS_TOKEN",
        ],
        "dashboard_url": "https://developers.facebook.com/apps/",
        "setup_url": "/settings/api-integrations#whatsapp",
        "test": _whatsapp_test,
    },
    {
        "key": "payment_gateway",
        "provider": "Razorpay",
        "plan": "Paid transaction fees",
        "required_vars": ["RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET"],
        "dashboard_url": "https://dashboard.razorpay.com/",
        "setup_url": "/settings/api-integrations#payment_gateway",
        "test": None,
    },
    {
        "key": "upi_qr",
        "provider": "Local UPI QR",
        "plan": "Free",
        "required_vars": ["Shop settings: UPI ID"],
        "dashboard_url": "/settings/shop",
        "setup_url": "/settings/api-integrations#upi_qr",
        "test": _upi_test,
    },
    {
        "key": "backup",
        "provider": "Encrypted Local Backup",
        "plan": "Free",
        "required_vars": ["BACKUP_ENCRYPTION_KEY"],
        "dashboard_url": "/account",
        "setup_url": "/settings/api-integrations#backup",
        "test": _backup_test,
    },
    {
        "key": "pdf",
        "provider": "ReportLab",
        "plan": "Free / open source",
        "required_vars": [],
        "dashboard_url": "https://www.reportlab.com/",
        "setup_url": "/settings/api-integrations#pdf",
        "test": _pdf_test,
    },
    {
        "key": "error_monitoring",
        "provider": "Sentry",
        "plan": "Free tier available",
        "required_vars": ["SENTRY_DSN"],
        "dashboard_url": "https://sentry.io/",
        "setup_url": "/settings/api-integrations#error_monitoring",
        "test": None,
    },
    {
        "key": "cloud_storage",
        "provider": "Supabase Storage",
        "plan": "Free tier available",
        "required_vars": ["SUPABASE_URL", "SUPABASE_SERVICE_ROLE_KEY"],
        "dashboard_url": "https://supabase.com/dashboard",
        "setup_url": "/settings/api-integrations#cloud_storage",
        "test": None,
    },
]


def mask_value(name: str) -> str:
    value = str(current_app.config.get(name, "") or "")
    if not value:
        return ""
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:3]}{'*' * (len(value) - 6)}{value[-3:]}"


def service_status(shop_id: int, definition: dict) -> dict:
    state = IntegrationState.query.filter_by(
        shop_id=shop_id, service_key=definition["key"]
    ).first()
    configured = all(
        bool(current_app.config.get(variable))
        for variable in definition["required_vars"]
        if variable not in ("Shop settings: UPI ID",)
    )
    if definition["key"] == "upi_qr":
        from flask_login import current_user

        configured = bool(current_user.shop.settings and current_user.shop.settings.upi_id)

    status = "not_configured"
    if state and not state.enabled:
        status = "not_configured"
    elif configured:
        status = (
            state.status
            if state and state.status != "not_configured"
            else "authentication_required"
        )
    elif state and state.status == "connection_failed":
        status = "connection_failed"

    return {
        **definition,
        "configured": configured,
        "status": status,
        "enabled": state.enabled if state else True,
        "last_success_at": state.last_success_at.isoformat() if state and state.last_success_at else None,
        "last_error": state.last_error if state else "",
        "testable": bool(definition["test"]),
        "masked_values": {
            variable: mask_value(variable)
            for variable in definition["required_vars"]
            if variable not in ("Shop settings: UPI ID",)
        },
    }


def test_service(shop_id: int, service_key: str) -> tuple[str, str]:
    definition = next(
        (item for item in SERVICE_DEFINITIONS if item["key"] == service_key), None
    )
    if not definition:
        return "not_configured", "Unknown integration."
    state = IntegrationState.query.filter_by(
        shop_id=shop_id, service_key=service_key
    ).first()
    if not state:
        state = IntegrationState(
            shop_id=shop_id,
            service_key=service_key,
            provider=definition["provider"],
        )
        db.session.add(state)
    if not definition["test"]:
        state.status = "not_configured"
        state.last_error = "This provider requires manual account setup."
        db.session.commit()
        return state.status, state.last_error

    ok, message = definition["test"]()
    state.enabled = True
    state.status = "connected" if ok else "connection_failed"
    state.last_error = "" if ok else message
    state.last_success_at = utcnow() if ok else state.last_success_at
    db.session.commit()
    return state.status, message
