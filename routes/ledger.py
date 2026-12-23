import csv
import io
import uuid
from datetime import date
from decimal import Decimal

from flask import Blueprint, Response, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from sqlalchemy import func, or_

from extensions import db
from models.billing import Invoice, Payment
from models.customer import Customer
from models.ledger import CustomerLedger, CustomerLedgerStatement
from models.user import User
from services.audit_service import log_action
from services.tenant import current_shop_id, get_shop_record_or_404, role_required

ledger_bp = Blueprint("ledger", __name__)

METHODS = ["cash", "upi", "bank_transfer", "card", "cheque", "store_credit", "other"]


def money(value):
    try:
        return Decimal(str(value or 0)).quantize(Decimal("0.01"))
    except Exception:
        return Decimal("0.00")


def parse_date(value, fallback=None):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return fallback


def customer_balance(shop_id, customer_id):
    debit = db.session.query(func.coalesce(func.sum(CustomerLedger.debit_amount), 0)).filter_by(shop_id=shop_id, customer_id=customer_id).scalar()
    credit = db.session.query(func.coalesce(func.sum(CustomerLedger.credit_amount), 0)).filter_by(shop_id=shop_id, customer_id=customer_id).scalar()
    ledger_balance = money(debit) - money(credit)
    has_ledger = db.session.query(CustomerLedger.id).filter_by(shop_id=shop_id, customer_id=customer_id).first() is not None
    if not has_ledger:
        customer = db.session.get(Customer, customer_id)
        return money(customer.outstanding_balance or 0) if customer else Decimal("0")
    return ledger_balance


def append_ledger(shop_id, customer, entry_type, amount, description, transaction_date, payment_method="cash", reference="", invoice=None, transaction_key=None):
    amount = money(amount)
    if amount <= 0:
        return None
    key = transaction_key or f"manual-{shop_id}-{customer.id}-{uuid.uuid4().hex}"
    existing = CustomerLedger.query.filter_by(shop_id=shop_id, transaction_key=key).first()
    if existing:
        return existing
    balance = customer_balance(shop_id, customer.id)
    balance = balance + amount if entry_type == "debit" else balance - amount
    row = CustomerLedger(
        shop_id=shop_id,
        customer_id=customer.id,
        invoice_id=invoice.id if invoice else None,
        ledger_id=f"LED-{date.today():%Y%m%d}-{uuid.uuid4().hex[:8].upper()}",
        transaction_key=key,
        transaction_date=transaction_date,
        entry_type=entry_type,
        description=description,
        invoice_number=invoice.invoice_number if invoice else "",
        payment_method=payment_method,
        reference_number=reference,
        debit_amount=amount if entry_type == "debit" else Decimal("0"),
        credit_amount=amount if entry_type == "credit" else Decimal("0"),
        balance_after=money(balance),
        created_by_user_id=current_user.id,
    )
    db.session.add(row)
    db.session.flush()
    customer.outstanding_balance = max(Decimal("0"), money(balance))
    return row


@ledger_bp.route("/ledger")
@login_required
def dashboard():
    shop_id = current_shop_id()
    rows = CustomerLedger.query.filter_by(shop_id=shop_id).all()
    stats = {
        "customer_credit": money(db.session.query(func.coalesce(func.sum(CustomerLedger.credit_amount), 0)).filter_by(shop_id=shop_id).scalar()),
        "outstanding": money(db.session.query(func.coalesce(func.sum(Customer.outstanding_balance), 0)).filter_by(shop_id=shop_id).scalar()),
        "debit_transactions": CustomerLedger.query.filter_by(shop_id=shop_id, entry_type="debit").count(),
        "credit_transactions": CustomerLedger.query.filter_by(shop_id=shop_id, entry_type="credit").count(),
    }
    customers = Customer.query.filter_by(shop_id=shop_id).order_by(Customer.name.asc()).all()
    recent = CustomerLedger.query.filter_by(shop_id=shop_id).order_by(CustomerLedger.transaction_date.desc(), CustomerLedger.id.desc()).limit(12).all()
    return render_template("ledger/dashboard.html", stats=stats, customers=customers, recent=recent)


@ledger_bp.route("/ledger/customers")
@login_required
def customers():
    shop_id = current_shop_id()
    q = (request.args.get("q") or "").strip()
    query = Customer.query.filter_by(shop_id=shop_id)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Customer.name.ilike(like), Customer.phone.ilike(like), Customer.gstin.ilike(like)))
    records = query.order_by(Customer.name.asc()).paginate(page=max(1, request.args.get("page", 1, type=int)), per_page=15, error_out=False)
    balances = {record.id: customer_balance(shop_id, record.id) for record in records.items}
    return render_template("ledger/customers.html", records=records, balances=balances, q=q)


@ledger_bp.route("/ledger/customer/<int:customer_id>")
@login_required
def customer_detail(customer_id: int):
    shop_id = current_shop_id()
    customer = get_shop_record_or_404(Customer, customer_id)
    date_from = parse_date(request.args.get("date_from"))
    date_to = parse_date(request.args.get("date_to"))
    invoice_number = (request.args.get("invoice") or "").strip()
    query = CustomerLedger.query.filter_by(shop_id=shop_id, customer_id=customer.id)
    if date_from:
        query = query.filter(CustomerLedger.transaction_date >= date_from)
    if date_to:
        query = query.filter(CustomerLedger.transaction_date <= date_to)
    if invoice_number:
        query = query.filter(CustomerLedger.invoice_number.ilike(f"%{invoice_number}%"))
    opening_balance = Decimal("0")
    if date_from:
        prior = CustomerLedger.query.filter(CustomerLedger.shop_id == shop_id, CustomerLedger.customer_id == customer.id, CustomerLedger.transaction_date < date_from).all()
        opening_balance = money(sum((r.debit_amount - r.credit_amount for r in prior), Decimal("0")))
    rows = query.order_by(CustomerLedger.transaction_date.asc(), CustomerLedger.id.asc()).all()
    total_debit = money(sum((r.debit_amount for r in rows), Decimal("0")))
    total_credit = money(sum((r.credit_amount for r in rows), Decimal("0")))
    closing_balance = money(opening_balance + total_debit - total_credit)
    invoices = Invoice.query.filter_by(shop_id=shop_id, customer_id=customer.id).order_by(Invoice.invoice_date.desc()).limit(100).all()
    return render_template("ledger/customer_detail.html", customer=customer, rows=rows, opening_balance=opening_balance, total_debit=total_debit, total_credit=total_credit, closing_balance=closing_balance, date_from=date_from, date_to=date_to, invoice_number=invoice_number, invoices=invoices, methods=METHODS)


@ledger_bp.route("/ledger/manual", methods=["POST"])
@login_required
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def manual_entry():
    shop_id = current_shop_id()
    customer = get_shop_record_or_404(Customer, request.form.get("customer_id", type=int))
    entry_type = (request.form.get("entry_type") or "credit").strip()
    amount = money(request.form.get("amount") or 0)
    if entry_type not in ("credit", "debit") or amount <= 0:
        flash("Valid entry type and amount are required.", "danger")
        return redirect(url_for("ledger.customer_detail", customer_id=customer.id))
    description = (request.form.get("description") or "Manual ledger adjustment").strip()
    method = (request.form.get("payment_method") or "cash").strip()
    if method not in METHODS:
        method = "other"
    transaction_date = parse_date(request.form.get("transaction_date"), date.today())
    append_ledger(shop_id, customer, entry_type, amount, description, transaction_date, method, (request.form.get("reference_number") or ""))
    db.session.flush()
    log_action(shop_id, current_user.id, "manual_ledger_entry", "customer_ledger", customer.id, f"{entry_type} {amount}")
    db.session.commit()
    flash("Ledger entry saved.", "success")
    return redirect(url_for("ledger.customer_detail", customer_id=customer.id))


@ledger_bp.route("/ledger/customer/<int:customer_id>/payment", methods=["POST"])
@login_required
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER, User.ROLE_CASHIER)
def partial_payment(customer_id: int):
    shop_id = current_shop_id()
    customer = get_shop_record_or_404(Customer, customer_id)
    amount = money(request.form.get("amount") or 0)
    invoice_id = request.form.get("invoice_id", type=int)
    invoice = get_shop_record_or_404(Invoice, invoice_id) if invoice_id else None
    if not amount or amount <= 0:
        flash("Payment amount must be greater than zero.", "danger")
        return redirect(url_for("ledger.customer_detail", customer_id=customer.id))

    outstanding = customer_balance(shop_id, customer.id)
    if amount > outstanding:
        flash("Payment cannot exceed the customer's outstanding balance.", "danger")
        return redirect(url_for("ledger.customer_detail", customer_id=customer.id))

    method = (request.form.get("payment_method") or "cash").strip()
    if method not in METHODS:
        method = "other"
    transaction_date = parse_date(request.form.get("transaction_date"), date.today())

    if invoice:
        if invoice.status != Invoice.STATUS_FINALIZED:
            flash("Payments can only be recorded on finalized invoices.", "danger")
            return redirect(url_for("ledger.customer_detail", customer_id=customer.id))
        if invoice.customer_id != customer.id:
            flash("The selected invoice does not belong to this customer.", "danger")
            return redirect(url_for("ledger.customer_detail", customer_id=customer.id))
        if amount > money(invoice.balance_due):
            flash("Payment cannot exceed the selected invoice's outstanding balance.", "danger")
            return redirect(url_for("ledger.customer_detail", customer_id=customer.id))

    key = f"ledger-payment-{invoice_id or 'manual'}-{uuid.uuid4().hex}"
    append_ledger(shop_id, customer, "credit", amount, "Customer partial payment", transaction_date, method, (request.form.get("reference_number") or ""), invoice, key)

    if invoice:
        payment = Payment(shop_id=shop_id, invoice_id=invoice.id, customer_id=customer.id, recorded_by_user_id=current_user.id, amount=amount, payment_method="cash" if method not in ("cash", "upi", "bank_transfer", "card") else method, reference_number=(request.form.get("reference_number") or ""), notes=(request.form.get("description") or ""))
        db.session.add(payment)
        invoice.paid_amount = money(invoice.paid_amount + amount)
        invoice.balance_due = money(max(Decimal("0"), invoice.grand_total - invoice.paid_amount))
        invoice.payment_status = "paid" if invoice.balance_due == 0 else "partially_paid"

    db.session.flush()
    log_action(shop_id, current_user.id, "customer_payment_recorded", "customer", customer.id, f"Payment {amount} via {method}")
    db.session.commit()
    flash("Payment recorded and outstanding balance updated.", "success")
    return redirect(url_for("ledger.customer_detail", customer_id=customer.id))


@ledger_bp.route("/ledger/customer/<int:customer_id>/statement.pdf")
@login_required
def statement_pdf(customer_id: int):
    customer = get_shop_record_or_404(Customer, customer_id)
    date_from = parse_date(request.args.get("date_from"))
    date_to = parse_date(request.args.get("date_to"))
    query = CustomerLedger.query.filter_by(shop_id=current_shop_id(), customer_id=customer.id)
    if date_from:
        query = query.filter(CustomerLedger.transaction_date >= date_from)
    if date_to:
        query = query.filter(CustomerLedger.transaction_date <= date_to)
    rows = query.order_by(CustomerLedger.transaction_date.asc(), CustomerLedger.id.asc()).all()

    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=A4)
    w, h = A4
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawCentredString(w / 2, h - 60, "CUSTOMER ACCOUNT STATEMENT")
    pdf.setFont("Helvetica", 10)
    pdf.drawString(50, h - 90, customer.name)
    pdf.drawString(50, h - 105, f"Mobile: {customer.phone}")
    y = h - 140
    pdf.setFont("Helvetica-Bold", 8)
    for x, title in [(50, "Date"), (110, "Invoice"), (180, "Description"), (360, "Debit"), (430, "Credit"), (500, "Balance")]:
        pdf.drawString(x, y, title)
    y -= 18
    pdf.setFont("Helvetica", 8)
    for row in rows:
        if y < 50:
            pdf.showPage()
            y = h - 50
        pdf.drawString(50, y, row.transaction_date.strftime("%d-%m-%Y")[:10])
        pdf.drawString(110, y, row.invoice_number[:12])
        pdf.drawString(180, y, row.description[:35])
        pdf.drawRightString(410, y, f"{row.debit_amount:.2f}")
        pdf.drawRightString(480, y, f"{row.credit_amount:.2f}")
        pdf.drawRightString(555, y, f"{row.balance_after:.2f}")
        y -= 16
    pdf.save()
    output.seek(0)
    return send_file(output, mimetype="application/pdf", as_attachment=True, download_name=f"{customer.name}-ledger-statement.pdf")


@ledger_bp.route("/ledger/customer/<int:customer_id>/statement.csv")
@login_required
def statement_csv(customer_id: int):
    customer = get_shop_record_or_404(Customer, customer_id)
    date_from = parse_date(request.args.get("date_from"))
    date_to = parse_date(request.args.get("date_to"))
    query = CustomerLedger.query.filter_by(shop_id=current_shop_id(), customer_id=customer.id)
    if date_from:
        query = query.filter(CustomerLedger.transaction_date >= date_from)
    if date_to:
        query = query.filter(CustomerLedger.transaction_date <= date_to)
    rows = query.order_by(CustomerLedger.transaction_date.asc(), CustomerLedger.id.asc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Date", "Invoice", "Description", "Payment Method", "Debit", "Credit", "Balance"])
    for row in rows:
        writer.writerow([row.transaction_date, row.invoice_number, row.description, row.payment_method, row.debit_amount, row.credit_amount, row.balance_after])
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": f"attachment; filename={customer.name}-ledger.csv"})
