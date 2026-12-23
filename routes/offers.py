import csv
import io
import uuid
from datetime import date
from decimal import Decimal

from flask import Blueprint, Response, flash, jsonify, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from sqlalchemy import func, or_

from extensions import db
from models.billing import Invoice
from models.catalog import Category, Product
from models.customer import Customer
from models.offers import CouponOffer, CouponUsage
from models.user import User
from services.audit_service import log_action
from services.tenant import current_shop_id, get_shop_record_or_404, role_required

offers_bp = Blueprint("offers", __name__)

OFFER_TYPES = ["flat", "percentage", "buy_one_get_one", "buy_x_get_y", "product_specific", "category_specific", "festival", "first_purchase", "customer_specific", "minimum_purchase"]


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


def id_csv(values):
    return ",".join(str(v) for v in values if v)


def parse_ids(value):
    if not value:
        return []
    try:
        return [int(v.strip()) for v in str(value).split(",") if v.strip().isdigit()]
    except Exception:
        return []


def new_offer_id():
    return f"OFF-{date.today():%Y%m%d}-{uuid.uuid4().hex[:8].upper()}"


def calculate_offer_discount(offer, customer_id, subtotal, quantity, items):
    today = date.today()
    if not offer.is_active:
        raise ValueError("This offer is inactive.")
    if today < offer.start_date:
        raise ValueError("This offer is not active yet.")
    if today > offer.end_date:
        raise ValueError("This offer has expired.")
    if subtotal < offer.minimum_purchase:
        raise ValueError(f"Minimum purchase of ₹{offer.minimum_purchase:.2f} is required.")
    if offer.minimum_quantity and quantity < offer.minimum_quantity:
        raise ValueError(f"Minimum quantity of {offer.minimum_quantity:g} is required.")

    shop_id = offer.shop_id
    applicable_customers = parse_ids(offer.applicable_customer_ids)
    if applicable_customers and customer_id not in applicable_customers:
        raise ValueError("This coupon is not applicable to the selected customer.")

    applicable_products = parse_ids(offer.applicable_product_ids)
    applicable_categories = parse_ids(offer.applicable_category_ids)
    eligible_subtotal = Decimal("0")
    for row in items:
        product_id = int(row.get("product_id") or 0)
        if not product_id:
            continue
        product = db.session.get(Product, product_id)
        if not product or product.shop_id != shop_id:
            continue
        applicable = not applicable_products and not applicable_categories
        if applicable_products:
            applicable = applicable or product_id in applicable_products
        if applicable_categories:
            applicable = applicable or product.category_id in applicable_categories
        if applicable:
            eligible_subtotal += money(money(row.get("quantity") or 0) * money(row.get("unit_price") or 0))

    if applicable_products or applicable_categories:
        if eligible_subtotal <= 0:
            raise ValueError("This coupon is not applicable to the selected products or categories.")
        subtotal_for_discount = eligible_subtotal
    else:
        subtotal_for_discount = subtotal

    if offer.offer_type == "first_purchase":
        prior = Invoice.query.filter_by(shop_id=shop_id, customer_id=customer_id, status=Invoice.STATUS_FINALIZED).first()
        if prior:
            raise ValueError("This first-purchase coupon has already been used.")

    if offer.maximum_usage:
        usage_count = CouponUsage.query.filter_by(shop_id=shop_id, offer_id=offer.id).count()
        if usage_count >= offer.maximum_usage:
            raise ValueError("This coupon has reached its maximum usage limit.")
    if offer.per_customer_usage:
        customer_usage = CouponUsage.query.filter_by(shop_id=shop_id, offer_id=offer.id, customer_id=customer_id).count()
        if customer_usage >= offer.per_customer_usage:
            raise ValueError("This customer has reached the coupon usage limit.")

    if offer.discount_type == "percent":
        discount = subtotal_for_discount * offer.discount_value / Decimal("100")
    else:
        discount = offer.discount_value

    if offer.offer_type == "buy_one_get_one":
        qualifying = sum(1 for row in items if int(row.get("quantity") or 0) >= 2)
        if not qualifying:
            raise ValueError("Buy 1 Get 1 requires at least 2 units of an eligible product.")
        discount = subtotal_for_discount * Decimal("0.50")
    elif offer.offer_type == "buy_x_get_y":
        buy_qty = offer.buy_quantity or 1
        get_qty = offer.get_quantity or 1
        total_qty = sum(money(row.get("quantity") or 0) for row in items)
        if total_qty < buy_qty:
            raise ValueError(f"This offer requires at least {buy_qty} units.")
        groups = int(total_qty // Decimal(str(buy_qty)))
        if groups:
            discount = min(subtotal_for_discount, subtotal_for_discount * Decimal(str(get_qty)) / total_qty)

    discount = money(discount)
    if offer.maximum_discount and discount > offer.maximum_discount:
        discount = money(offer.maximum_discount)
    discount = min(discount, money(subtotal_for_discount))
    if discount <= 0:
        raise ValueError("Coupon discount could not be calculated.")
    return discount


@offers_bp.route("/offers")
@login_required
def dashboard():
    shop_id = current_shop_id()
    today = date.today()
    offers = CouponOffer.query.filter_by(shop_id=shop_id).all()
    usages = CouponUsage.query.filter_by(shop_id=shop_id).all()
    stats = {
        "total": len(offers),
        "active": sum(1 for o in offers if o.is_active and o.start_date <= today <= o.end_date),
        "expired": sum(1 for o in offers if o.end_date < today),
        "used": len(usages),
        "discount": money(sum((u.discount_amount for u in usages), Decimal("0"))),
    }
    recent = CouponOffer.query.filter_by(shop_id=shop_id).order_by(CouponOffer.created_at.desc()).limit(10).all()
    return render_template("offers/dashboard.html", stats=stats, recent=recent)


@offers_bp.route("/offers/all")
@login_required
def index():
    shop_id = current_shop_id()
    q = (request.args.get("q") or "").strip()
    status = (request.args.get("status") or "all").strip()
    today = date.today()
    query = CouponOffer.query.filter_by(shop_id=shop_id)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(CouponOffer.offer_name.ilike(like), CouponOffer.coupon_code.ilike(like)))
    if status == "active":
        query = query.filter(CouponOffer.is_active.is_(True), CouponOffer.start_date <= today, CouponOffer.end_date >= today)
    elif status == "inactive":
        query = query.filter(CouponOffer.is_active.is_(False))
    elif status == "upcoming":
        query = query.filter(CouponOffer.start_date > today)
    elif status == "expired":
        query = query.filter(CouponOffer.end_date < today)
    records = query.order_by(CouponOffer.created_at.desc()).paginate(page=max(1, request.args.get("page", 1, type=int)), per_page=15, error_out=False)
    usage_counts = {r.id: CouponUsage.query.filter_by(shop_id=shop_id, offer_id=r.id).count() for r in records.items}
    discount_totals = {r.id: money(db.session.query(func.coalesce(func.sum(CouponUsage.discount_amount), 0)).filter_by(shop_id=shop_id, offer_id=r.id).scalar()) for r in records.items}
    return render_template("offers/index.html", records=records, q=q, status=status, usage_counts=usage_counts, discount_totals=discount_totals)


@offers_bp.route("/offers/new")
@login_required
def add():
    shop_id = current_shop_id()
    return render_template("offers/form.html", offer=None, offer_types=OFFER_TYPES, products=Product.query.filter_by(shop_id=shop_id, is_active=True).order_by(Product.name).all(), categories=Category.query.filter_by(shop_id=shop_id).order_by(Category.name).all(), customers=Customer.query.filter_by(shop_id=shop_id).order_by(Customer.name).all(), today=date.today())


@offers_bp.route("/offers/save", methods=["POST"])
@login_required
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def save():
    shop_id = current_shop_id()
    offer_id = request.form.get("offer_record_id", type=int)
    offer_name = (request.form.get("offer_name") or "").strip()
    coupon_code = (request.form.get("coupon_code") or "").strip().upper()
    start_date = parse_date(request.form.get("start_date"))
    end_date = parse_date(request.form.get("end_date"))
    if not offer_name or not coupon_code or not start_date or not end_date:
        flash("Offer name, coupon code, start date and expiry date are required.", "danger")
        return redirect(url_for("offers.add"))
    if end_date < start_date:
        flash("Expiry date cannot be before the start date.", "danger")
        return redirect(url_for("offers.add"))
    duplicate = CouponOffer.query.filter_by(shop_id=shop_id, coupon_code=coupon_code)
    if offer_id:
        duplicate = duplicate.filter(CouponOffer.id != offer_id)
    if duplicate.first():
        flash("This coupon code is already in use.", "danger")
        return redirect(url_for("offers.edit", offer_id=offer_id) if offer_id else url_for("offers.add"))

    if offer_id:
        offer = get_shop_record_or_404(CouponOffer, offer_id)
        action = "coupon_offer_updated"
    else:
        offer = CouponOffer(shop_id=shop_id, offer_id=new_offer_id())
        db.session.add(offer)
        action = "coupon_offer_created"

    offer.offer_name = offer_name
    offer.coupon_code = coupon_code
    offer.description = (request.form.get("description") or "").strip()
    offer.offer_type = request.form.get("offer_type") if request.form.get("offer_type") in OFFER_TYPES else "flat"
    offer.discount_type = "percent" if request.form.get("discount_type") == "percent" else "flat"
    offer.discount_value = money(request.form.get("discount_value") or 0)
    if offer.discount_type == "percent":
        offer.discount_value = min(money(100), offer.discount_value)
    offer.minimum_purchase = money(request.form.get("minimum_purchase") or 0)
    offer.maximum_discount = money(request.form.get("maximum_discount") or 0)
    offer.start_date = start_date
    offer.end_date = end_date
    offer.applicable_product_ids = id_csv(request.form.getlist("applicable_product_ids"))
    offer.applicable_category_ids = id_csv(request.form.getlist("applicable_category_ids"))
    offer.applicable_customer_ids = id_csv(request.form.getlist("applicable_customer_ids"))
    offer.minimum_quantity = money(request.form.get("minimum_quantity") or 0)
    try:
        offer.maximum_usage = int(request.form.get("maximum_usage") or 0)
        offer.per_customer_usage = int(request.form.get("per_customer_usage") or 0)
        offer.buy_quantity = int(request.form.get("buy_quantity") or 0)
        offer.get_quantity = int(request.form.get("get_quantity") or 0)
    except ValueError:
        offer.maximum_usage = offer.per_customer_usage = offer.buy_quantity = offer.get_quantity = 0
    offer.stackable = request.form.get("stackable") == "on"
    offer.is_active = request.form.get("is_active") != "off"
    offer.created_by_user_id = current_user.id
    db.session.flush()
    log_action(shop_id, current_user.id, action, "coupon_offer", offer.id, offer.offer_id)
    db.session.commit()
    flash("Coupon offer saved successfully.", "success")
    return redirect(url_for("offers.detail", offer_id=offer.id))


@offers_bp.route("/offers/<int:offer_id>")
@login_required
def detail(offer_id: int):
    offer = get_shop_record_or_404(CouponOffer, offer_id)
    usages = CouponUsage.query.filter_by(shop_id=current_shop_id(), offer_id=offer.id).order_by(CouponUsage.used_at.desc()).all()
    return render_template("offers/detail.html", offer=offer, usages=usages)


@offers_bp.route("/offers/<int:offer_id>/edit")
@login_required
def edit(offer_id: int):
    shop_id = current_shop_id()
    offer = get_shop_record_or_404(CouponOffer, offer_id)
    return render_template("offers/form.html", offer=offer, offer_types=OFFER_TYPES, products=Product.query.filter_by(shop_id=shop_id, is_active=True).order_by(Product.name).all(), categories=Category.query.filter_by(shop_id=shop_id).order_by(Category.name).all(), customers=Customer.query.filter_by(shop_id=shop_id).order_by(Customer.name).all(), today=date.today())


@offers_bp.route("/offers/<int:offer_id>/toggle", methods=["POST"])
@login_required
def toggle(offer_id: int):
    offer = get_shop_record_or_404(CouponOffer, offer_id)
    offer.is_active = not offer.is_active
    db.session.flush()
    log_action(current_shop_id(), current_user.id, "coupon_offer_toggled", "coupon_offer", offer.id, offer.offer_id)
    db.session.commit()
    flash("Offer status updated.", "success")
    return redirect(request.referrer or url_for("offers.index"))


@offers_bp.route("/offers/<int:offer_id>/duplicate", methods=["POST"])
@login_required
def duplicate(offer_id: int):
    shop_id = current_shop_id()
    source = get_shop_record_or_404(CouponOffer, offer_id)
    code = f"{source.coupon_code}-COPY"
    suffix = 1
    while CouponOffer.query.filter_by(shop_id=shop_id, coupon_code=code).first():
        suffix += 1
        code = f"{source.coupon_code}-COPY{suffix}"
    duplicate_offer = CouponOffer(
        shop_id=shop_id, offer_id=new_offer_id(), offer_name=f"{source.offer_name} Copy", coupon_code=code,
        description=source.description, offer_type=source.offer_type, discount_type=source.discount_type,
        discount_value=source.discount_value, minimum_purchase=source.minimum_purchase, maximum_discount=source.maximum_discount,
        start_date=source.start_date, end_date=source.end_date,
        applicable_product_ids=source.applicable_product_ids, applicable_category_ids=source.applicable_category_ids,
        applicable_customer_ids=source.applicable_customer_ids, minimum_quantity=source.minimum_quantity,
        maximum_usage=source.maximum_usage, per_customer_usage=source.per_customer_usage,
        buy_quantity=source.buy_quantity, get_quantity=source.get_quantity, stackable=source.stackable,
        is_active=False, created_by_user_id=current_user.id,
    )
    db.session.add(duplicate_offer)
    db.session.flush()
    log_action(shop_id, current_user.id, "coupon_offer_duplicated", "coupon_offer", duplicate_offer.id, duplicate_offer.offer_id)
    db.session.commit()
    flash("Offer duplicated as inactive.", "success")
    return redirect(url_for("offers.edit", offer_id=duplicate_offer.id))


@offers_bp.route("/offers/<int:offer_id>/delete", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def delete(offer_id: int):
    offer = get_shop_record_or_404(CouponOffer, offer_id)
    if CouponUsage.query.filter_by(shop_id=current_shop_id(), offer_id=offer.id).first():
        offer.is_active = False
        action = "coupon_offer_archived"
        message = "Offer has usage history, so it was archived instead of deleted."
    else:
        db.session.delete(offer)
        action = "coupon_offer_deleted"
        message = "Offer deleted successfully."
    db.session.flush()
    log_action(current_shop_id(), current_user.id, action, "coupon_offer", offer.id, offer.offer_id)
    db.session.commit()
    flash(message, "success")
    return redirect(url_for("offers.index"))


@offers_bp.route("/api/offers/validate", methods=["POST"])
@login_required
def api_validate():
    shop_id = current_shop_id()
    data = request.get_json(silent=True) or {}
    code = (data.get("coupon_code") or "").strip().upper()
    customer_id = int(data.get("customer_id") or 0)
    items = data.get("items") or []
    subtotal = sum((money(row.get("quantity") or 0) * money(row.get("unit_price") or 0) for row in items), Decimal("0"))
    quantity = sum((money(row.get("quantity") or 0) for row in items), Decimal("0"))
    offer = CouponOffer.query.filter_by(shop_id=shop_id, coupon_code=code, is_active=True).first()
    if not offer:
        return jsonify({"error": "Invalid or inactive coupon code."}), 404
    try:
        discount = calculate_offer_discount(offer, customer_id, subtotal, quantity, items)
        final_amount = money(subtotal - discount)
        return jsonify({"valid": True, "offer_id": offer.id, "offer_name": offer.offer_name, "coupon_code": offer.coupon_code, "discount": float(discount), "original_amount": float(subtotal), "final_amount": float(final_amount)})
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@offers_bp.route("/offers/export/csv")
@login_required
def export_csv():
    offers = CouponOffer.query.filter_by(shop_id=current_shop_id()).order_by(CouponOffer.created_at.desc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Offer ID", "Offer Name", "Coupon Code", "Type", "Discount", "Start", "Expiry", "Active", "Usage", "Total Discount"])
    for offer in offers:
        usage_count = CouponUsage.query.filter_by(shop_id=current_shop_id(), offer_id=offer.id).count()
        total = db.session.query(func.coalesce(func.sum(CouponUsage.discount_amount), 0)).filter_by(shop_id=current_shop_id(), offer_id=offer.id).scalar()
        writer.writerow([offer.offer_id, offer.offer_name, offer.coupon_code, offer.offer_type, offer.discount_value, offer.start_date, offer.end_date, offer.is_active, usage_count, money(total)])
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=coupon-offers.csv"})
