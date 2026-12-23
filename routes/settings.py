from pathlib import Path
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_file, send_from_directory, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from config import INDIAN_STATES, STATE_CODE_TO_NAME
from extensions import db
from models.billing import Invoice
from models.shop import Shop, ShopSettings, utcnow
from models.user import User
from services.audit_service import log_action
from services.pdf_service import TEMPLATE_CHOICES
from services.tenant import current_shop_id, get_shop_record_or_404, role_required, save_shop_upload
from services.payment_service import build_upi_uri, generate_upi_qr_png

settings_bp = Blueprint("settings", __name__)


@settings_bp.route("/uploads/<path:rel_path>")
@login_required
def serve_upload(rel_path: str):
    """Serve shop-owned uploaded assets (logos/signatures) with strict tenant verification."""
    shop_id = current_shop_id()
    expected_prefix = f"shop_{shop_id}/"
    if not rel_path.startswith(expected_prefix) or ".." in rel_path:
        abort(403)
    upload_root = Path(current_app.config["UPLOAD_FOLDER"])
    return send_from_directory(str(upload_root), rel_path)


@settings_bp.route("/settings/shop", methods=["GET", "POST"])
@role_required(User.ROLE_OWNER)
def shop_profile():
    shop_id = current_shop_id()
    shop = db.session.get(Shop, shop_id)
    settings = shop.settings or ShopSettings(shop_id=shop.id)
    if not shop.settings:
        db.session.add(settings)
        db.session.flush()

    if request.method == "POST":
        shop.name = (request.form.get("name") or shop.name).strip()
        shop.owner_name = (request.form.get("owner_name") or shop.owner_name).strip()
        shop.business_type = (request.form.get("business_type") or shop.business_type).strip()
        shop.address = (request.form.get("address") or "").strip()
        shop.phone = (request.form.get("phone") or shop.phone).strip()
        shop.email = (request.form.get("email") or shop.email).strip()
        shop.gstin = (request.form.get("gstin") or "").strip().upper()
        shop.pan = (request.form.get("pan") or "").strip().upper()
        shop.registration_number = (request.form.get("registration_number") or "").strip()

        state_code = (request.form.get("state_code") or shop.state_code).strip()
        shop.state_code = state_code
        shop.state = STATE_CODE_TO_NAME.get(state_code, shop.state)

        prefix = (request.form.get("invoice_prefix") or "INV").strip().upper()[:16]
        settings.invoice_prefix = prefix or "INV"
        tpl = request.form.get("default_template") or "professional_gst"
        if tpl in dict(TEMPLATE_CHOICES):
            settings.default_template = tpl
        settings.bank_name = (request.form.get("bank_name") or "").strip()
        settings.account_holder_name = (request.form.get("account_holder_name") or shop.owner_name).strip()
        settings.account_number = (request.form.get("account_number") or "").strip()
        settings.account_type = (request.form.get("account_type") or "").strip()
        settings.ifsc_code = (request.form.get("ifsc_code") or "").strip().upper()
        settings.branch_name = (request.form.get("branch_name") or "").strip()
        settings.upi_id = (request.form.get("upi_id") or "").strip()
        settings.invoice_footer = (request.form.get("invoice_footer") or "").strip()
        settings.terms_conditions = (request.form.get("terms_conditions") or "").strip()
        rounding = request.form.get("rounding_mode") or "nearest"
        if rounding in ("nearest", "up", "down", "none"):
            settings.rounding_mode = rounding
        settings.enable_igst_auto = bool(request.form.get("enable_igst_auto"))

        try:
            logo_file = request.files.get("logo")
            if logo_file and logo_file.filename:
                shop.logo_path = save_shop_upload(logo_file, shop.id, "logo")
            sig_file = request.files.get("signature")
            if sig_file and sig_file.filename:
                shop.signature_path = save_shop_upload(sig_file, shop.id, "signature")
            stamp_file = request.files.get("stamp")
            if stamp_file and stamp_file.filename:
                shop.stamp_path = save_shop_upload(stamp_file, shop.id, "stamp")
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("settings.shop_profile"))

        log_action(shop_id, current_user.id, "shop_profile_updated", "shop", shop.id, shop.name)
        db.session.commit()
        flash("Shop profile and invoice settings updated.", "success")
        return redirect(url_for("settings.shop_profile"))

    return render_template(
        "settings/shop_profile.html",
        shop=shop,
        settings=settings,
        states=INDIAN_STATES,
        templates=TEMPLATE_CHOICES,
    )


@settings_bp.route("/settings/invoice-customization", methods=["GET", "POST"])
@role_required(User.ROLE_OWNER)
def invoice_customization():
    shop_id = current_shop_id()
    shop = db.session.get(Shop, shop_id)
    settings = shop.settings or ShopSettings(shop_id=shop.id)
    if not shop.settings:
        db.session.add(settings)
        db.session.flush()

    if request.method == "POST":
        shop.name = (request.form.get("name") or shop.name).strip()
        shop.owner_name = (request.form.get("owner_name") or shop.owner_name).strip()
        shop.address = (request.form.get("address") or "").strip()
        shop.phone = (request.form.get("phone") or shop.phone).strip()
        shop.email = (request.form.get("email") or shop.email).strip()
        shop.gstin = (request.form.get("gstin") or "").strip().upper()
        shop.pan = (request.form.get("pan") or "").strip().upper()

        settings.invoice_heading = (request.form.get("invoice_heading") or "INVOICE").strip()[:40]
        color = (request.form.get("brand_color") or "#1E7A45").strip()
        settings.brand_color = color if len(color) == 7 and color.startswith("#") else "#1E7A45"
        settings.default_template = request.form.get("default_template") or settings.default_template
        if settings.default_template not in dict(TEMPLATE_CHOICES):
            settings.default_template = "professional_gst"

        settings.account_holder_name = (request.form.get("account_holder_name") or shop.owner_name).strip()
        settings.bank_name = (request.form.get("bank_name") or "").strip()
        settings.account_number = (request.form.get("account_number") or "").strip()
        settings.ifsc_code = (request.form.get("ifsc_code") or "").strip().upper()
        settings.account_type = (request.form.get("account_type") or "").strip()
        settings.upi_id = (request.form.get("upi_id") or "").strip()
        settings.terms_conditions = (request.form.get("terms_conditions") or "").strip()
        settings.invoice_footer = (request.form.get("invoice_footer") or "").strip()
        settings.payment_terms = (request.form.get("payment_terms") or "").strip()
        settings.return_policy = (request.form.get("return_policy") or "").strip()
        settings.show_gstin = bool(request.form.get("show_gstin"))
        settings.show_pan = bool(request.form.get("show_pan"))
        settings.show_bank_details = bool(request.form.get("show_bank_details"))
        settings.show_upi_qr = False

        try:
            logo_file = request.files.get("logo")
            if logo_file and logo_file.filename:
                shop.logo_path = save_shop_upload(logo_file, shop.id, "logo")
            sig_file = request.files.get("signature")
            if sig_file and sig_file.filename:
                shop.signature_path = save_shop_upload(sig_file, shop.id, "signature")
            stamp_file = request.files.get("stamp")
            if stamp_file and stamp_file.filename:
                shop.stamp_path = save_shop_upload(stamp_file, shop.id, "stamp")
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("settings.invoice_customization"))

        log_action(shop_id, current_user.id, "invoice_customization_updated", "shop", shop.id, shop.name)
        db.session.commit()
        flash("Invoice customization saved.", "success")
        return redirect(url_for("settings.invoice_customization"))

    latest_invoice = Invoice.query.filter_by(shop_id=shop_id).order_by(Invoice.id.desc()).first()
    preview_url = (
        url_for("invoices.print_view", invoice_id=latest_invoice.id, template=settings.default_template)
        if latest_invoice else None
    )
    return render_template(
        "settings/invoice_customization.html",
        shop=shop,
        settings=settings,
        templates=TEMPLATE_CHOICES,
        preview_url=preview_url,
    )


@settings_bp.route("/settings/upi-qr")
@role_required(User.ROLE_OWNER)
def upi_qr():
    shop = db.session.get(Shop, current_shop_id())
    settings = shop.settings
    if not settings or not settings.upi_id:
        flash("Configure a UPI ID in Shop Profile before generating a QR.", "warning")
        return redirect(url_for("settings.shop_profile"))
    return render_template("settings/upi_qr.html", shop=shop, upi_id=settings.upi_id)


@settings_bp.route("/settings/upi-qr/image")
@role_required(User.ROLE_OWNER)
def upi_qr_image():
    shop = db.session.get(Shop, current_shop_id())
    settings = shop.settings
    if not settings or not settings.upi_id:
        abort(400)
    amount = request.args.get("amount", type=float)
    note = (request.args.get("note") or "SmartBill payment").strip()
    try:
        uri = build_upi_uri(settings.upi_id, shop.name, amount, note)
    except ValueError as exc:
        abort(400, description=str(exc))
    output = generate_upi_qr_png(uri)
    return send_file(
        output,
        mimetype="image/png",
        as_attachment=False,
        download_name="smartbill-upi-qr.png",
    )


@settings_bp.route("/settings/employees")
@role_required(User.ROLE_OWNER)
def employees():
    shop_id = current_shop_id()
    staff = User.query.filter_by(shop_id=shop_id).order_by(User.created_at.asc()).all()

    inv_stats_rows = (
        db.session.query(
            Invoice.created_by_user_id,
            func.count(Invoice.id),
            func.coalesce(func.sum(Invoice.grand_total), 0),
        )
        .filter(Invoice.shop_id == shop_id, Invoice.status == Invoice.STATUS_FINALIZED)
        .group_by(Invoice.created_by_user_id)
        .all()
    )
    emp_stats = {row[0]: {"count": row[1], "total": float(row[2])} for row in inv_stats_rows}

    selected_emp_id = request.args.get("employee_id", type=int)
    employee_invoices = []
    if selected_emp_id:
        emp = get_shop_record_or_404(User, selected_emp_id)
        employee_invoices = (
            Invoice.query.filter_by(shop_id=shop_id, created_by_user_id=emp.id)
            .order_by(Invoice.invoice_date.desc(), Invoice.id.desc())
            .limit(30)
            .all()
        )

    return render_template(
        "settings/employees.html",
        employees=staff,
        emp_stats=emp_stats,
        selected_emp_id=selected_emp_id,
        employee_invoices=employee_invoices,
    )


@settings_bp.route("/settings/employees/save", methods=["POST"])
@role_required(User.ROLE_OWNER)
def save_employee():
    shop_id = current_shop_id()
    user_id = request.form.get("user_id", type=int)
    full_name = (request.form.get("full_name") or "").strip()
    email = (request.form.get("email") or "").strip().lower()
    phone = (request.form.get("phone") or "").strip()
    role = (request.form.get("role") or User.ROLE_CASHIER).strip()
    password = request.form.get("password") or ""

    if not full_name or "@" not in email:
        flash("Full name and valid email are required.", "danger")
        return redirect(url_for("settings.employees"))

    if role not in (User.ROLE_MANAGER, User.ROLE_STAFF, User.ROLE_CASHIER, User.ROLE_OWNER):
        role = User.ROLE_CASHIER

    dup_q = User.query.filter_by(email=email)
    if user_id:
        dup_q = dup_q.filter(User.id != user_id)
    if dup_q.first():
        flash("That email address is already registered on SmartBill.", "danger")
        return redirect(url_for("settings.employees"))

    if user_id:
        emp = get_shop_record_or_404(User, user_id)
        if emp.id == current_user.id and role != User.ROLE_OWNER:
            flash("You cannot downgrade your own owner role.", "danger")
            return redirect(url_for("settings.employees"))
        emp.full_name = full_name
        emp.email = email
        emp.phone = phone
        emp.role = role
        if password:
            if len(password) < 6:
                flash("Password must be at least 6 characters.", "danger")
                return redirect(url_for("settings.employees"))
            emp.set_password(password)
        action = "employee_updated"
    else:
        if len(password) < 6:
            flash("A password (minimum 6 characters) is required for new employees.", "danger")
            return redirect(url_for("settings.employees"))
        if role == User.ROLE_OWNER:
            role = User.ROLE_MANAGER
        emp = User(
            shop_id=shop_id,
            full_name=full_name,
            email=email,
            phone=phone,
            role=role,
            is_active=True,
            mobile_verified=True,
            mobile_verified_at=utcnow(),
        )
        emp.set_password(password)
        db.session.add(emp)
        action = "employee_created"

    db.session.flush()
    log_action(shop_id, current_user.id, action, "user", emp.id, f"{emp.email} ({emp.role})")
    db.session.commit()
    flash(f"Employee '{emp.full_name}' saved.", "success")
    return redirect(url_for("settings.employees"))


@settings_bp.route("/settings/employees/<int:user_id>/toggle", methods=["POST"])
@role_required(User.ROLE_OWNER)
def toggle_employee(user_id: int):
    shop_id = current_shop_id()
    emp = get_shop_record_or_404(User, user_id)
    if emp.id == current_user.id:
        flash("You cannot deactivate your own owner account.", "danger")
        return redirect(url_for("settings.employees"))

    emp.is_active = not emp.is_active
    log_action(
        shop_id,
        current_user.id,
        "employee_toggled",
        "user",
        emp.id,
        f"{emp.email} -> {'active' if emp.is_active else 'inactive'}",
    )
    db.session.commit()
    flash(
        f"Employee '{emp.full_name}' is now {'active' if emp.is_active else 'deactivated'}.",
        "info",
    )
    return redirect(url_for("settings.employees"))
