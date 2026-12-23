from datetime import date
from io import StringIO
import csv

from flask import Blueprint, Response, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_
from config import INDIAN_STATES, STATE_CODE_TO_NAME
from extensions import db
from models.billing import Invoice, InvoiceItem, Payment
from models.catalog import Product
from models.customer import Customer
from models.ledger import CustomerLedger
from models.offers import CouponUsage
from models.returns import ReturnExchange
from models.user import User
from models.warranty import Warranty
from services.audit_service import log_action
from services.tenant import current_shop_id, get_shop_record_or_404, role_required

customers_bp = Blueprint("customers", __name__)


def financial_year_for_date(value: date) -> str:
    start_year = value.year if value.month >= 4 else value.year - 1
    return f"{start_year}-{str(start_year + 1)[-2:]}"


def current_financial_year() -> str:
    return financial_year_for_date(date.today())


@customers_bp.route("/customers")
@login_required
def index():
    shop_id = current_shop_id()
    q = (request.args.get("q") or "").strip()
    financial_year = (request.args.get("year") or "all").strip()
    page = max(1, request.args.get("page", 1, type=int))

    query = Customer.query.filter_by(shop_id=shop_id)
    if financial_year != "all":
        query = query.filter(Customer.financial_year == financial_year)
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(Customer.name.ilike(like), Customer.phone.ilike(like), Customer.gstin.ilike(like))
        )

    pagination = query.order_by(Customer.name.asc()).paginate(page=page, per_page=15, error_out=False)
    stored_years = db.session.query(Customer.financial_year).filter_by(shop_id=shop_id).distinct().all()
    year_choices = sorted({row[0] for row in stored_years if row[0]}, reverse=True)
    if current_financial_year() not in year_choices:
        year_choices.insert(0, current_financial_year())
    deletion_stats = {}
    for customer in pagination.items:
        invoices = Invoice.query.filter_by(shop_id=shop_id, customer_id=customer.id).all()
        deletion_stats[customer.id] = {
            "invoices": len(invoices),
            "items": sum(InvoiceItem.query.filter_by(shop_id=shop_id, invoice_id=invoice.id).count() for invoice in invoices),
            "payments": Payment.query.filter_by(shop_id=shop_id, customer_id=customer.id).count(),
        }

    return render_template(
        "customers/index.html",
        customers=pagination.items,
        pagination=pagination,
        states=INDIAN_STATES,
        q=q,
        financial_year=financial_year,
        year_choices=year_choices,
        current_financial_year=current_financial_year(),
        deletion_stats=deletion_stats,
    )


@customers_bp.route("/customers/save", methods=["POST"])
@login_required
def save_customer():
    shop_id = current_shop_id()
    customer_id = request.form.get("customer_id", type=int)
    name = (request.form.get("name") or "").strip()
    phone = (request.form.get("phone") or "").strip()
    email = (request.form.get("email") or "").strip()
    billing_address = (request.form.get("billing_address") or "").strip()
    state_code = (request.form.get("state_code") or "").strip()
    gstin = (request.form.get("gstin") or "").strip().upper()
    pan = (request.form.get("pan") or "").strip().upper()
    financial_year = (request.form.get("financial_year") or current_financial_year()).strip()

    if not name or not phone:
        flash("Customer name and mobile number are required.", "danger")
        return redirect(url_for("customers.index"))

    if customer_id:
        customer = get_shop_record_or_404(Customer, customer_id)
        action = "customer_updated"
    else:
        customer = Customer(shop_id=shop_id)
        db.session.add(customer)
        action = "customer_created"

    customer.name = name
    customer.phone = phone
    customer.email = email
    customer.billing_address = billing_address
    customer.state_code = state_code
    customer.state = STATE_CODE_TO_NAME.get(state_code, "")
    customer.gstin = gstin
    customer.pan = pan
    customer.financial_year = financial_year

    db.session.flush()
    log_action(shop_id, current_user.id, action, "customer", customer.id, customer.name)
    db.session.commit()

    flash(f"Customer '{customer.name}' saved successfully.", "success")
    return redirect(url_for("customers.index"))


@customers_bp.route("/customers/<int:customer_id>")
@login_required
def detail(customer_id: int):
    shop_id = current_shop_id()
    customer = get_shop_record_or_404(Customer, customer_id)
    invoices = (
        Invoice.query.filter_by(shop_id=shop_id, customer_id=customer.id)
        .order_by(Invoice.invoice_date.desc(), Invoice.id.desc())
        .all()
    )
    payments = (
        Payment.query.filter_by(shop_id=shop_id, customer_id=customer.id)
        .order_by(Payment.paid_at.desc())
        .all()
    )
    deletion_stats = {
        "invoices": len(invoices),
        "items": sum(InvoiceItem.query.filter_by(shop_id=shop_id, invoice_id=invoice.id).count() for invoice in invoices),
        "payments": len(payments),
    }
    return render_template(
        "customers/detail.html",
        customer=customer,
        invoices=invoices,
        payments=payments,
        states=INDIAN_STATES,
        deletion_stats=deletion_stats,
    )


@customers_bp.route("/customers/<int:customer_id>/export")
@login_required
def export_customer(customer_id: int):
    """Export the complete customer backup before permanent deletion."""
    shop_id = current_shop_id()
    customer = get_shop_record_or_404(Customer, customer_id)
    invoices = Invoice.query.filter_by(shop_id=shop_id, customer_id=customer.id).order_by(Invoice.invoice_date.asc()).all()

    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(["Customer Name", "Mobile", "Email", "Address", "State", "GSTIN", "PAN", "Financial Year"])
    writer.writerow([customer.name, customer.phone, customer.email, customer.billing_address,
                     customer.state, customer.gstin, customer.pan, customer.financial_year])
    writer.writerow([])
    writer.writerow(["Invoice Number", "Invoice Date", "Financial Year", "Status", "Payment Status",
                     "Subtotal", "Taxable Amount", "CGST", "SGST", "IGST", "Grand Total", "Paid", "Balance Due"])
    for invoice in invoices:
        writer.writerow([
            invoice.invoice_number, invoice.invoice_date.isoformat(),
            getattr(invoice, "financial_year", financial_year_for_date(invoice.invoice_date)),
            invoice.status, invoice.payment_status, invoice.subtotal, invoice.taxable_amount,
            invoice.cgst_amount, invoice.sgst_amount, invoice.igst_amount,
            invoice.grand_total, invoice.paid_amount, invoice.balance_due,
        ])
        writer.writerow(["Invoice Items"])
        writer.writerow(["Product", "SKU", "HSN/SAC", "Quantity", "Unit", "Rate", "Discount", "GST%", "Line Total"])
        for item in invoice.items:
            writer.writerow([item.product_name_snapshot, item.sku_snapshot,
                             getattr(item, "hsn_sac_snapshot", ""), item.quantity, item.unit_snapshot,
                             item.unit_price, item.discount_amount, item.gst_rate, item.line_total])
        writer.writerow(["Payments"])
        writer.writerow(["Date", "Method", "Reference", "Amount", "Notes"])
        for payment in invoice.payments:
            writer.writerow([payment.paid_at.isoformat(), payment.payment_method,
                             payment.reference_number, payment.amount, payment.notes])
        writer.writerow([])

    filename = f"{customer.name.strip().replace(' ', '_') or 'customer'}_{customer.financial_year}_backup.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@customers_bp.route("/customers/<int:customer_id>/delete", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def delete_customer(customer_id: int):
    shop_id = current_shop_id()
    customer = get_shop_record_or_404(Customer, customer_id)

    confirmation = (request.form.get("confirmation") or "").strip()
    if confirmation.upper() != "DELETE":
        flash("Type DELETE to permanently delete this customer record.", "danger")
        return redirect(url_for("customers.detail", customer_id=customer.id))

    dependent_counts = {
        "invoices": Invoice.query.filter_by(shop_id=shop_id, customer_id=customer.id).count(),
        "payments": Payment.query.filter_by(shop_id=shop_id, customer_id=customer.id).count(),
        "ledger entries": CustomerLedger.query.filter_by(shop_id=shop_id, customer_id=customer.id).count(),
        "warranties": Warranty.query.filter_by(shop_id=shop_id, customer_id=customer.id).count(),
        "returns/exchanges": ReturnExchange.query.filter_by(shop_id=shop_id, customer_id=customer.id).count(),
        "coupon usages": CouponUsage.query.filter_by(shop_id=shop_id, customer_id=customer.id).count(),
    }
    dependencies = [label for label, count in dependent_counts.items() if count]
    if dependencies:
        flash(
            "Customer has financial or service history and cannot be deleted. "
            f"Existing records: {', '.join(dependencies)}.",
            "danger",
        )
        return redirect(url_for("customers.detail", customer_id=customer.id))

    name = customer.name
    financial_year = customer.financial_year
    log_action(
        shop_id,
        current_user.id,
        "customer_deleted",
        "customer",
        customer.id,
        f"{name} ({financial_year})",
    )
    db.session.delete(customer)
    db.session.commit()

    flash(f"Customer '{name}' deleted.", "success")
    return redirect(url_for("customers.index", year=financial_year))


@customers_bp.route("/api/customers/quick-create", methods=["POST"])
@login_required
def api_quick_create():
    shop_id = current_shop_id()
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    phone = (data.get("phone") or "").strip()
    email = (data.get("email") or "").strip()
    billing_address = (data.get("billing_address") or "").strip()
    state_code = (data.get("state_code") or "").strip()
    gstin = (data.get("gstin") or "").strip().upper()
    pan = (data.get("pan") or "").strip().upper()
    financial_year = (data.get("financial_year") or current_financial_year()).strip()

    if not name or not phone:
        return jsonify({"error": "Customer name and mobile number are required."}), 400

    customer = Customer(
        shop_id=shop_id,
        name=name,
        phone=phone,
        email=email,
        billing_address=billing_address,
        state_code=state_code,
        state=STATE_CODE_TO_NAME.get(state_code, ""),
        gstin=gstin,
        pan=pan,
        financial_year=financial_year,
    )
    db.session.add(customer)
    db.session.flush()
    log_action(shop_id, current_user.id, "customer_quick_created", "customer", customer.id, customer.name)
    db.session.commit()
    return jsonify({"customer": customer.to_dict()}), 201
