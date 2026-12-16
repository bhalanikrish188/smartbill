from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_
from config import INDIAN_STATES, STATE_CODE_TO_NAME
from extensions import db
from models.billing import Invoice, Payment
from models.customer import Customer
from models.user import User
from services.audit_service import log_action
from services.tenant import current_shop_id, get_shop_record_or_404, role_required

customers_bp = Blueprint("customers", __name__)


@customers_bp.route("/customers")
@login_required
def index():
    shop_id = current_shop_id()
    q = (request.args.get("q") or "").strip()
    page = max(1, request.args.get("page", 1, type=int))

    query = Customer.query.filter_by(shop_id=shop_id)
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(Customer.name.ilike(like), Customer.phone.ilike(like), Customer.gstin.ilike(like))
        )

    pagination = query.order_by(Customer.name.asc()).paginate(page=page, per_page=15, error_out=False)
    return render_template(
        "customers/index.html",
        customers=pagination.items,
        pagination=pagination,
        states=INDIAN_STATES,
        q=q,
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
    return render_template(
        "customers/detail.html",
        customer=customer,
        invoices=invoices,
        payments=payments,
        states=INDIAN_STATES,
    )


@customers_bp.route("/customers/<int:customer_id>/delete", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def delete_customer(customer_id: int):
    shop_id = current_shop_id()
    customer = get_shop_record_or_404(Customer, customer_id)
    if Invoice.query.filter_by(shop_id=shop_id, customer_id=customer.id).first():
        flash("Cannot delete customer with existing invoices.", "danger")
        return redirect(url_for("customers.index"))

    log_action(shop_id, current_user.id, "customer_deleted", "customer", customer.id, customer.name)
    db.session.delete(customer)
    db.session.commit()
    flash(f"Customer '{customer.name}' deleted.", "success")
    return redirect(url_for("customers.index"))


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
    )
    db.session.add(customer)
    db.session.flush()
    log_action(shop_id, current_user.id, "customer_quick_created", "customer", customer.id, customer.name)
    db.session.commit()
    return jsonify({"customer": customer.to_dict()}), 201
