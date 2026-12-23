import re
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote
import requests
from flask import current_app


def normalize_whatsapp_phone(phone: str, default_country_code: str = "91") -> str:
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 10:
        return f"{default_country_code}{digits}"
    if digits.startswith("0") and len(digits) == 11:
        return f"{default_country_code}{digits[1:]}"
    return digits


def build_whatsapp_message(invoice) -> str:
    shop = invoice.shop
    customer = invoice.customer
    amt = f"Rs. {Decimal(str(invoice.grand_total)):,.2f}"
    bal = f"Rs. {Decimal(str(invoice.balance_due)):,.2f}"
    lines = [
        f"Hello {invoice.display_customer_name or 'Customer'},",
        f"Thank you for shopping with *{shop.name}*!",
        "",
        f"Invoice No: *{invoice.invoice_number}*",
        f"Date: {invoice.invoice_date.strftime('%d-%b-%Y')}",
        f"Total Amount: *{amt}*",
        f"Payment Status: {invoice.display_status.replace('_', ' ').title()}",
    ]
    if Decimal(str(invoice.balance_due or 0)) > Decimal("0"):
        lines.append(f"Balance Due: {bal}")
    if shop.settings and shop.settings.upi_id:
        lines.append(f"UPI Payment ID: {shop.settings.upi_id}")
    lines.append("")
    lines.append("Please find your invoice PDF attached or contact us for any queries.")
    return "\n".join(lines)


def build_whatsapp_share_url(phone: str, message: str) -> str:
    cc = current_app.config.get("WHATSAPP_DEFAULT_COUNTRY_CODE", "91")
    norm = normalize_whatsapp_phone(phone, cc)
    return f"https://wa.me/{norm}?text={quote(message)}"


def is_whatsapp_cloud_configured() -> bool:
    cfg = current_app.config
    return bool(
        cfg.get("WHATSAPP_API_ENABLED")
        and cfg.get("WHATSAPP_PHONE_NUMBER_ID")
        and cfg.get("WHATSAPP_ACCESS_TOKEN")
    )


def send_whatsapp_cloud_pdf(phone: str, pdf_path: Path, caption: str, filename: str) -> tuple[bool, str]:
    """
    Optional WhatsApp Business Cloud API integration for automated PDF document delivery.
    Never fakes success if credentials are missing or API fails.
    """
    if not is_whatsapp_cloud_configured():
        return (
            False,
            "WhatsApp Business Cloud API is not configured. Set WHATSAPP_API_ENABLED=true, "
            "WHATSAPP_PHONE_NUMBER_ID, and WHATSAPP_ACCESS_TOKEN in .env.",
        )

    if not pdf_path.exists():
        return False, "Generated invoice PDF file not found."

    cfg = current_app.config
    version = cfg.get("WHATSAPP_API_VERSION", "v21.0")
    phone_id = cfg["WHATSAPP_PHONE_NUMBER_ID"]
    token = cfg["WHATSAPP_ACCESS_TOKEN"]
    to_number = normalize_whatsapp_phone(phone, cfg.get("WHATSAPP_DEFAULT_COUNTRY_CODE", "91"))
    if len(to_number) < 10:
        return False, "Customer phone number is invalid for WhatsApp delivery."

    headers = {"Authorization": f"Bearer {token}"}
    media_url = f"https://graph.facebook.com/{version}/{phone_id}/media"
    msg_url = f"https://graph.facebook.com/{version}/{phone_id}/messages"

    try:
        with pdf_path.open("rb") as fh:
            upload_resp = requests.post(
                media_url,
                headers=headers,
                data={"messaging_product": "whatsapp", "type": "application/pdf"},
                files={"file": (filename, fh, "application/pdf")},
                timeout=20,
            )
        if upload_resp.status_code >= 400:
            return False, f"WhatsApp media upload error ({upload_resp.status_code}): {upload_resp.text}"

        media_id = upload_resp.json().get("id")
        if not media_id:
            return False, "WhatsApp media upload did not return a media ID."

        payload = {
            "messaging_product": "whatsapp",
            "to": to_number,
            "type": "document",
            "document": {
                "id": media_id,
                "caption": caption[:1024],
                "filename": filename,
            },
        }
        send_resp = requests.post(msg_url, headers=headers, json=payload, timeout=20)
        if send_resp.status_code >= 400:
            return False, f"WhatsApp message send error ({send_resp.status_code}): {send_resp.text}"

        return True, f"Invoice PDF delivered via WhatsApp Cloud API to +{to_number}."
    except Exception as exc:
        return False, f"WhatsApp Cloud API request failed: {exc}"
