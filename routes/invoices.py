from datetime import date
from decimal import Decimal
from flask import Blueprint, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_
from extensions import db
from models.billing import Invoice, Payment
from models.catalog import Product
from models.customer import Customer
from models.shop import utcnow
from models.user import User
from services.audit_service import log_action
from services.email_service import is_smtp_configured
from services.invoice_calc import allocate_credit_note_number, money, to_decimal
from services.pdf_service import TEMPLATE_CHOICES, generate_invoice_pdf
from services.tenant import current_shop_id, get_shop_record_or_404, role_required
from services.whatsapp_service import (
    build_whatsapp_message,
    build_whatsapp_share_url,
    is_whatsapp_cloud_configured,
)

invoices_bp = Blueprint("invoices", __name__)


@invoices_bp.route("/invoices")
@login_required
def index():
    shop_id = current_shop_id()
    q = (request.args.get("q") or "").strip()
    status_filter = (request.args.get("status") or "").strip()
    date_from = (request.args.get("date_from") or "").strip()
    date_to = (request.args.get("date_to") or "").strip()
    page = max(1, request.args.get("page", 1, type=int))

    query = Invoice.query.join(Customer, Customer.id == Invoice.customer_id).filter(Invoice.shop_id == shop_id)

    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(Invoice.invoice_number.ilike(like), Customer.name.ilike(like), Customer.phone.ilike(like))
        )

    if status_filter in ("paid", "partially_paid", "unpaid"):
        query = query.filter(
            Invoice.status == Invoice.STATUS_FINALIZED,
            Invoice.payment_status == status_filter,
        )
    elif status_filter in ("draft", "cancelled"):
        query = query.filter(Invoice.status == status_filter)

    if date_from:
        try:
            query = query.filter(Invoice.invoice_date >= date.fromisoformat(date_from))
        except ValueError:
            pass
    if date_to:
        try:
            query = query.filter(Invoice.invoice_date <= date.fromisoformat(date_to))
        except ValueError:
            pass

    pagination = query.order_by(Invoice.invoice_date.desc(), Invoice.id.desc()).paginate(
        page=page, per_page=15, error_out=False
    )

    return render_template(
        "invoices/index.html",
        invoices=pagination.items,
        pagination=pagination,
        q=q,
        status_filter=status_filter,
        date_from=date_from,
        date_to=date_to,
    )


@invoices_bp.route("/invoices/<int:invoice_id>")
@login_required
def detail(invoice_id: int):
    invoice = get_shop_record_or_404(Invoice, invoice_id)
    wa_message = build_whatsapp_message(invoice)
    wa_url = build_whatsapp_share_url(invoice.customer.phone, wa_message)
    return render_template(
        "invoices/detail.html",
        invoice=invoice,
        templates=TEMPLATE_CHOICES,
        wa_message=wa_message,
        wa_url=wa_url,
        smtp_configured=is_smtp_configured(),
        wa_cloud_configured=is_whatsapp_cloud_configured(),
        payment_methods=Payment.VALID_METHODS,
    )


@invoices_bp.route("/invoices/<int:invoice_id>/print")
@login_required
def print_view(invoice_id: int):
    invoice = get_shop_record_or_404(Invoice, invoice_id)
    template_name = request.args.get("template") or invoice.template_name
    if template_name not in dict(TEMPLATE_CHOICES):
        template_name = invoice.template_name
    return render_template(
        "invoices/print_preview.html",
        invoice=invoice,
        template_name=template_name,
    )


@invoices_bp.route("/invoices/<int:invoice_id>/pdf")
@login_required
def download_pdf(invoice_id: int):
    invoice = get_shop_record_or_404(Invoice, invoice_id)
    template_name = request.args.get("template") or invoice.template_name
    if template_name not in dict(TEMPLATE_CHOICES):
        template_name = invoice.template_name

    pdf_path = generate_invoice_pdf(invoice, template_name)
    as_attachment = request.args.get("download", "1") == "1"
    return send_file(
        str(pdf_path),
        mimetype="application/pdf",
        as_attachment=as_attachment,
        download_name=f"{invoice.invoice_number}.pdf",
    )


@invoices_bp.route("/invoices/<int:invoice_id>/payment", methods=["POST"])
@login_required
def record_payment(invoice_id: int):
    shop_id = current_shop_id()
    invoice = get_shop_record_or_404(Invoice, invoice_id)

    if invoice.status != Invoice.STATUS_FINALIZED:
        flash("Payments can only be recorded on finalized invoices.", "danger")
        return redirect(url_for("invoices.detail", invoice_id=invoice.id))

    amount = money(to_decimal(request.form.get("amount"), "0"))
    method = (request.form.get("payment_method") or Payment.METHOD_CASH).strip()
    if method not in Payment.VALID_METHODS or method == Payment.METHOD_CREDIT:
        method = Payment.METHOD_CASH

    balance_due = money(Decimal(str(invoice.balance_due or 0)))
    if amount <= Decimal("0.00"):
        flash("Payment amount must be greater than zero.", "danger")
        return redirect(url_for("invoices.detail", invoice_id=invoice.id))
    if amount > balance_due:
        amount = balance_due

    payment = Payment(
        shop_id=shop_id,
        invoice_id=invoice.id,
        customer_id=invoice.customer_id,
        recorded_by_user_id=current_user.id,
        amount=amount,
        payment_method=method,
        reference_number=(request.form.get("reference_number") or "").strip(),
        notes=(request.form.get("notes") or "").strip(),
    )
    db.session.add(payment)

    invoice.paid_amount = money(Decimal(str(invoice.paid_amount or 0)) + amount)
    invoice.balance_due = money(Decimal(str(invoice.grand_total)) - invoice.paid_amount)
    if invoice.balance_due <= Decimal("0.00"):
        invoice.balance_due = Decimal("0.00")
        invoice.payment_status = Invoice.PAY_PAID
    else:
        invoice.payment_status = Invoice.PAY_PARTIAL

    customer = invoice.customer
    cust_bal = Decimal(str(customer.outstanding_balance or 0))
    customer.outstanding_balance = max(Decimal("0.00"), money(cust_bal - amount))

    log_action(
        shop_id,
        current_user.id,
        "payment_recorded",
        "invoice",
        invoice.id,
        f"{invoice.invoice_number} | +{amount} via {method}",
    )
    db.session.commit()
    flash(f"Payment of Rs. {amount:,.2f} recorded for {invoice.invoice_number}.", "success")
    return redirect(url_for("invoices.detail", invoice_id=invoice.id))


@invoices_bp.route("/invoices/<int:invoice_id>/cancel", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def cancel_invoice(invoice_id: int):
    shop_id = current_shop_id()
    invoice = get_shop_record_or_404(Invoice, invoice_id)

    if invoice.status == Invoice.STATUS_CANCELLED:
        flash("Invoice is already cancelled.", "warning")
        return redirect(url_for("invoices.detail", invoice_id=invoice.id))

    reason = (request.form.get("reason") or "").strip()
    if len(reason) < 3:
        flash("Please provide a cancellation reason (at least 3 characters).", "danger")
        return redirect(url_for("invoices.detail", invoice_id=invoice.id))

    was_finalized = invoice.status == Invoice.STATUS_FINALIZED
    invoice.status = Invoice.STATUS_CANCELLED
    invoice.cancelled_reason = reason
    invoice.cancelled_at = utcnow()
    invoice.cancelled_by_user_id = current_user.id

    if was_finalized:
        invoice.credit_note_number = allocate_credit_note_number(shop_id)
        # Restore inventory quantities
        for item in invoice.items:
            if item.product_id:
                prod = Product.query.filter_by(id=item.product_id, shop_id=shop_id).first()
                if prod:
                    prod.stock_qty = Decimal(str(prod.stock_qty)) + Decimal(str(item.quantity))

        # Reduce customer's outstanding balance by unpaid amount on this invoice
        unpaid = Decimal(str(invoice.balance_due or 0))
        if unpaid > Decimal("0"):
            cust = invoice.customer
            cust.outstanding_balance = max(
                Decimal("0.00"),
                money(Decimal(str(cust.outstanding_balance or 0)) - unpaid),
            )
        invoice.balance_due = Decimal("0.00")

    log_action(
        shop_id,
        current_user.id,
        "invoice_cancelled",
        "invoice",
        invoice.id,
        f"{invoice.invoice_number} | Credit Note: {invoice.credit_note_number} | Reason: {reason}",
    )
    db.session.commit()
    flash(
        f"Invoice {invoice.invoice_number} cancelled"
        + (f" with Credit Note {invoice.credit_note_number}." if invoice.credit_note_number else "."),
        "info",
    )
    return redirect(url_for("invoices.detail", invoice_id=invoice.id))
