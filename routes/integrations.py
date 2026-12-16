from decimal import Decimal
from flask import Blueprint, flash, jsonify, redirect, request, url_for
from flask_login import current_user, login_required
from extensions import db
from models.billing import Invoice
from services.audit_service import log_action
from services.email_service import send_invoice_email
from services.pdf_service import generate_invoice_pdf
from services.tenant import current_shop_id, get_shop_record_or_404
from services.whatsapp_service import build_whatsapp_message, send_whatsapp_cloud_pdf

integrations_bp = Blueprint("integrations", __name__)


@integrations_bp.route("/invoices/<int:invoice_id>/send-email", methods=["POST"])
@login_required
def send_email(invoice_id: int):
    shop_id = current_shop_id()
    invoice = get_shop_record_or_404(Invoice, invoice_id)

    data = request.get_json(silent=True) if request.is_json else request.form
    recipient = (data.get("email") or invoice.customer.email or "").strip()
    subject = (data.get("subject") or f"Invoice {invoice.invoice_number} from {invoice.shop.name}").strip()
    default_body = (
        f"Dear {invoice.customer.name},\n\n"
        f"Please find attached your invoice {invoice.invoice_number} dated "
        f"{invoice.invoice_date.strftime('%d-%b-%Y')} for Rs. {Decimal(str(invoice.grand_total)):,.2f}.\n\n"
        f"Thank you for your business!\n{invoice.shop.name}\n{invoice.shop.phone}"
    )
    body = (data.get("body") or default_body).strip()

    pdf_path = generate_invoice_pdf(invoice, invoice.template_name)
    ok, msg = send_invoice_email(
        recipient_email=recipient,
        subject=subject,
        body_text=body,
        pdf_path=pdf_path,
        attachment_name=f"{invoice.invoice_number}.pdf",
    )

    log_action(
        shop_id,
        current_user.id,
        "invoice_email_sent" if ok else "invoice_email_failed",
        "invoice",
        invoice.id,
        f"To: {recipient} | {msg}",
    )
    db.session.commit()

    if request.is_json:
        return jsonify({"success": ok, "message": msg}), (200 if ok else 400)

    flash(msg, "success" if ok else "danger")
    return redirect(url_for("invoices.detail", invoice_id=invoice.id))


@integrations_bp.route("/invoices/<int:invoice_id>/whatsapp-cloud", methods=["POST"])
@login_required
def whatsapp_cloud_send(invoice_id: int):
    shop_id = current_shop_id()
    invoice = get_shop_record_or_404(Invoice, invoice_id)

    data = request.get_json(silent=True) if request.is_json else request.form
    phone = (data.get("phone") or invoice.customer.phone or "").strip()
    caption = (data.get("message") or build_whatsapp_message(invoice)).strip()

    pdf_path = generate_invoice_pdf(invoice, invoice.template_name)
    ok, msg = send_whatsapp_cloud_pdf(
        phone=phone,
        pdf_path=pdf_path,
        caption=caption,
        filename=f"{invoice.invoice_number}.pdf",
    )

    log_action(
        shop_id,
        current_user.id,
        "whatsapp_cloud_sent" if ok else "whatsapp_cloud_failed",
        "invoice",
        invoice.id,
        f"To: {phone} | {msg}",
    )
    db.session.commit()

    if request.is_json:
        return jsonify({"success": ok, "message": msg}), (200 if ok else 400)

    flash(msg, "success" if ok else "warning")
    return redirect(url_for("invoices.detail", invoice_id=invoice.id))
