import csv
import io
import uuid
from datetime import date, timedelta

from flask import Blueprint, Response, abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from extensions import db
from models.billing import Invoice
from models.catalog import Product
from models.customer import Customer
from models.warranty import Warranty, WarrantyRenewal, WarrantyService
from services.audit_service import log_action
from services.tenant import current_shop_id, get_shop_record_or_404, role_required
from models.user import User

warranty_bp = Blueprint("warranty", __name__)


def parse_date(value, fallback=None):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return fallback


def unique_warranty_id():
    return f"WTY-{date.today():%Y%m%d}-{uuid.uuid4().hex[:8].upper()}"


@warranty_bp.route("/warranty")
@login_required
def dashboard():
    shop_id = current_shop_id()
    today = date.today()
    records = Warranty.query.filter_by(shop_id=shop_id).all()
    active = sum(1 for w in records if w.display_status == "Active")
    soon = sum(1 for w in records if w.display_status == "Expiring Soon")
    expired = sum(1 for w in records if w.display_status == "Expired")
    under_service = sum(1 for w in records if w.status == "under_service")
    recent = Warranty.query.filter_by(shop_id=shop_id).order_by(Warranty.created_at.desc()).limit(8).all()
    return render_template("warranty/dashboard.html", stats={"active": active, "soon": soon, "expired": expired, "under_service": under_service}, recent=recent)


@warranty_bp.route("/warranty/all")
@login_required
def index():
    shop_id = current_shop_id()
    q = (request.args.get("q") or "").strip()
    status = (request.args.get("status") or "all").strip()
    query = Warranty.query.filter_by(shop_id=shop_id)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Warranty.customer_name.ilike(like), Warranty.mobile_number.ilike(like), Warranty.product_name.ilike(like), Warranty.serial_number.ilike(like), Warranty.warranty_id.ilike(like)))
    if status != "all":
        if status == "under_service":
            query = query.filter_by(status="under_service")
        elif status == "expired":
            query = query.filter(Warranty.warranty_expiry_date < date.today())
        elif status == "expiring":
            query = query.filter(Warranty.warranty_expiry_date >= date.today(), Warranty.warranty_expiry_date <= date.today() + timedelta(days=30))
        elif status == "active":
            query = query.filter(Warranty.warranty_expiry_date > date.today() + timedelta(days=30), Warranty.status != "under_service")
    records = query.order_by(Warranty.warranty_expiry_date.asc()).paginate(page=max(1, request.args.get("page", 1, type=int)), per_page=15, error_out=False)
    return render_template("warranty/index.html", records=records, q=q, status=status)


@warranty_bp.route("/warranty/add")
@login_required
def add():
    shop_id = current_shop_id()
    return render_template("warranty/form.html", warranty=None, customers=Customer.query.filter_by(shop_id=shop_id).order_by(Customer.name).all(), products=Product.query.filter_by(shop_id=shop_id, is_active=True).order_by(Product.name).all(), invoices=Invoice.query.filter_by(shop_id=shop_id).order_by(Invoice.invoice_date.desc()).limit(100).all(), today=date.today())


@warranty_bp.route("/warranty/save", methods=["POST"])
@login_required
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER, User.ROLE_CASHIER)
def save():
    shop_id = current_shop_id()
    record_id = request.form.get("warranty_record_id", type=int)
    customer_id = request.form.get("customer_id", type=int)
    product_id = request.form.get("product_id", type=int)
    invoice_id = request.form.get("invoice_id", type=int) or None
    customer = get_shop_record_or_404(Customer, customer_id) if customer_id else None
    product = get_shop_record_or_404(Product, product_id) if product_id else None
    serial = (request.form.get("serial_number") or "").strip()
    if not customer or not product or not serial:
        flash("Customer, product, and serial number are required.", "danger")
        return redirect(url_for("warranty.add"))

    if invoice_id:
        invoice = get_shop_record_or_404(Invoice, invoice_id)
        invoice_number = invoice.invoice_number
    else:
        invoice_number = (request.form.get("invoice_number") or "").strip()

    duplicate = Warranty.query.filter_by(shop_id=shop_id, serial_number=serial)
    if record_id:
        duplicate = duplicate.filter(Warranty.id != record_id)
    if duplicate.first():
        flash("This serial number already has a warranty record.", "danger")
        return redirect(url_for("warranty.edit", warranty_id=record_id) if record_id else url_for("warranty.add"))

    purchase = parse_date(request.form.get("purchase_date"), date.today())
    start = parse_date(request.form.get("warranty_start_date"), purchase)
    expiry = parse_date(request.form.get("warranty_expiry_date"))
    if not expiry:
        flash("Warranty expiry date is required.", "danger")
        return redirect(url_for("warranty.edit", warranty_id=record_id) if record_id else url_for("warranty.add"))

    if record_id:
        record = get_shop_record_or_404(Warranty, record_id)
        action = "warranty_updated"
    else:
        record = Warranty(shop_id=shop_id, warranty_id=unique_warranty_id())
        db.session.add(record)
        action = "warranty_created"

    record.customer_id = customer.id
    record.product_id = product.id
    record.invoice_id = invoice_id
    record.customer_name = customer.name
    record.mobile_number = customer.phone
    record.product_name = product.name
    record.serial_number = serial
    record.invoice_number = invoice_number
    record.purchase_date = purchase
    record.warranty_start_date = start
    record.warranty_expiry_date = expiry
    record.status = request.form.get("status") if request.form.get("status") in ("active", "under_service") else "active"
    record.notes = (request.form.get("notes") or "").strip()
    record.created_by_user_id = current_user.id
    db.session.flush()
    log_action(shop_id, current_user.id, action, "warranty", record.id, record.warranty_id)
    db.session.commit()
    flash("Warranty record saved successfully.", "success")
    return redirect(url_for("warranty.detail", warranty_id=record.id))


@warranty_bp.route("/warranty/<int:warranty_id>")
@login_required
def detail(warranty_id: int):
    record = get_shop_record_or_404(Warranty, warranty_id)
    renewals = record.renewals.order_by(WarrantyRenewal.renewal_date.desc()).all()
    services = record.services.order_by(WarrantyService.service_date.desc()).all()
    return render_template("warranty/detail.html", warranty=record, renewals=renewals, services=services)


@warranty_bp.route("/warranty/<int:warranty_id>/edit")
@login_required
def edit(warranty_id: int):
    shop_id = current_shop_id()
    record = get_shop_record_or_404(Warranty, warranty_id)
    return render_template("warranty/form.html", warranty=record, customers=Customer.query.filter_by(shop_id=shop_id).order_by(Customer.name).all(), products=Product.query.filter_by(shop_id=shop_id, is_active=True).order_by(Product.name).all(), invoices=Invoice.query.filter_by(shop_id=shop_id).order_by(Invoice.invoice_date.desc()).limit(100).all(), today=date.today())


@warranty_bp.route("/warranty/<int:warranty_id>/delete", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def delete(warranty_id: int):
    record = get_shop_record_or_404(Warranty, warranty_id)
    db.session.delete(record)
    log_action(current_shop_id(), current_user.id, "warranty_deleted", "warranty", warranty_id, record.warranty_id)
    db.session.commit()
    flash("Warranty deleted.", "success")
    return redirect(url_for("warranty.index"))


@warranty_bp.route("/warranty/<int:warranty_id>/renew", methods=["POST"])
@login_required
def renew(warranty_id: int):
    shop_id = current_shop_id()
    record = get_shop_record_or_404(Warranty, warranty_id)
    renewed_to = parse_date(request.form.get("renewed_to"))
    if not renewed_to:
        flash("Renewal expiry date is required.", "danger")
        return redirect(url_for("warranty.detail", warranty_id=warranty_id))
    renewed_from = record.warranty_expiry_date
    renewal = WarrantyRenewal(shop_id=shop_id, warranty_id=record.id, renewal_date=date.today(), renewed_from=renewed_from, renewed_to=renewed_to, renewal_amount=request.form.get("renewal_amount") or 0, notes=(request.form.get("notes") or "").strip(), created_by_user_id=current_user.id)
    record.warranty_expiry_date = renewed_to
    record.status = "active"
    db.session.add(renewal)
    db.session.flush()
    log_action(shop_id, current_user.id, "warranty_renewed", "warranty", record.id, record.warranty_id)
    db.session.commit()
    flash("Warranty renewed successfully.", "success")
    return redirect(url_for("warranty.detail", warranty_id=warranty_id))


@warranty_bp.route("/warranty/<int:warranty_id>/service", methods=["POST"])
@login_required
def service(warranty_id: int):
    shop_id = current_shop_id()
    record = get_shop_record_or_404(Warranty, warranty_id)
    service = WarrantyService(shop_id=shop_id, warranty_id=record.id, service_date=parse_date(request.form.get("service_date"), date.today()), issue_description=(request.form.get("issue_description") or "").strip(), action_taken=(request.form.get("action_taken") or "").strip(), service_status=(request.form.get("service_status") or "open"), service_cost=request.form.get("service_cost") or 0, notes=(request.form.get("notes") or "").strip(), created_by_user_id=current_user.id)
    record.status = "under_service"
    db.session.add(service)
    db.session.flush()
    log_action(shop_id, current_user.id, "warranty_service_added", "warranty", record.id, record.warranty_id)
    db.session.commit()
    flash("Warranty service record added.", "success")
    return redirect(url_for("warranty.detail", warranty_id=warranty_id))


@warranty_bp.route("/warranty/<int:warranty_id>/remind")
@login_required
def remind(warranty_id: int):
    record = get_shop_record_or_404(Warranty, warranty_id)
    phone = "".join(ch for ch in record.mobile_number if ch.isdigit())
    message = f"Hello {record.customer_name}, your warranty for {record.product_name} (Serial: {record.serial_number}) expires on {record.warranty_expiry_date.strftime('%d-%m-%Y')}. - {current_user.shop.name}"
    if not phone:
        flash("Customer mobile number is missing.", "warning")
        return redirect(url_for("warranty.detail", warranty_id=warranty_id))
    country_phone = phone if phone.startswith("91") and len(phone) > 10 else "91" + phone
    return redirect(f"https://wa.me/{country_phone}?text={__import__('urllib.parse', fromlist=['quote']).quote(message)}")


@warranty_bp.route("/warranty/<int:warranty_id>/certificate")
@login_required
def certificate(warranty_id: int):
    record = get_shop_record_or_404(Warranty, warranty_id)
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=A4)
    w, h = A4
    pdf.setTitle(f"Warranty Certificate {record.warranty_id}")
    pdf.setFont("Helvetica-Bold", 20)
    pdf.drawCentredString(w / 2, h - 80, "WARRANTY CERTIFICATE")
    pdf.setFont("Helvetica", 11)
    lines = [
        f"Warranty ID: {record.warranty_id}", f"Customer: {record.customer_name}", f"Mobile: {record.mobile_number}",
        f"Product: {record.product_name}", f"Serial Number: {record.serial_number}", f"Invoice: {record.invoice_number or '-'}",
        f"Purchase Date: {record.purchase_date.strftime('%d-%m-%Y')}", f"Warranty Start: {record.warranty_start_date.strftime('%d-%m-%Y')}",
        f"Warranty Expiry: {record.warranty_expiry_date.strftime('%d-%m-%Y')}", f"Status: {record.display_status}",
    ]
    y = h - 130
    for line in lines:
        pdf.drawString(80, y, line)
        y -= 30
    pdf.setFont("Helvetica-Oblique", 9)
    pdf.drawCentredString(w / 2, 60, f"Issued by {current_user.shop.name}")
    pdf.showPage()
    pdf.save()
    output.seek(0)
    return send_file(output, mimetype="application/pdf", as_attachment=True, download_name=f"{record.warranty_id}-certificate.pdf")


@warranty_bp.route("/warranty/export/csv")
@login_required
def export_csv():
    records = Warranty.query.filter_by(shop_id=current_shop_id()).order_by(Warranty.created_at.desc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Warranty ID", "Customer", "Mobile", "Product", "Serial", "Invoice", "Purchase Date", "Start Date", "Expiry Date", "Status"])
    for record in records:
        writer.writerow([record.warranty_id, record.customer_name, record.mobile_number, record.product_name, record.serial_number, record.invoice_number, record.purchase_date, record.warranty_start_date, record.warranty_expiry_date, record.display_status])
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=warranties.csv"})
