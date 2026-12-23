from decimal import Decimal
import io
import uuid

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.graphics.barcode import code128
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for, send_file
from flask_login import current_user, login_required
from sqlalchemy import or_
from extensions import db
from models.billing import InvoiceItem
from models.catalog import Category, Product
from models.user import User
from services.audit_service import log_action
from services.invoice_calc import to_decimal
from services.tenant import current_shop_id, get_shop_record_or_404, role_required

products_bp = Blueprint("products", __name__)

UNIT_CHOICES = ["PCS", "KG", "G", "LTR", "ML", "BOX", "PACK", "MTR", "DOZEN", "SET"]
GST_CHOICES = [0, 5, 12, 18, 28]


@products_bp.route("/products")
@login_required
def index():
    shop_id = current_shop_id()
    q = (request.args.get("q") or "").strip()
    category_id = request.args.get("category_id", type=int)
    stock_filter = (request.args.get("stock") or "").strip()
    page = max(1, request.args.get("page", 1, type=int))

    query = Product.query.filter_by(shop_id=shop_id, is_active=True)
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(Product.name.ilike(like), Product.sku.ilike(like), Product.barcode.ilike(like))
        )
    if category_id:
        query = query.filter(Product.category_id == category_id)
    if stock_filter == "low":
        query = query.filter(Product.stock_qty <= Product.low_stock_threshold)
    elif stock_filter == "out":
        query = query.filter(Product.stock_qty <= 0)

    pagination = query.order_by(Product.name.asc()).paginate(page=page, per_page=15, error_out=False)
    categories = Category.query.filter_by(shop_id=shop_id).order_by(Category.name.asc()).all()

    return render_template(
        "products/index.html",
        products=pagination.items,
        pagination=pagination,
        categories=categories,
        unit_choices=UNIT_CHOICES,
        gst_choices=GST_CHOICES,
        q=q,
        category_id=category_id,
        stock_filter=stock_filter,
    )


@products_bp.route("/products/save", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def save_product():
    shop_id = current_shop_id()
    product_id = request.form.get("product_id", type=int)
    name = (request.form.get("name") or "").strip()
    sku = (request.form.get("sku") or "").strip().upper()
    hsn_sac = (request.form.get("hsn_sac") or "").strip().upper()
    barcode = (request.form.get("barcode") or "").strip()
    if barcode:
        duplicate_barcode = Product.query.filter_by(shop_id=shop_id, barcode=barcode)
        if product_id:
            duplicate_barcode = duplicate_barcode.filter(Product.id != product_id)
        if duplicate_barcode.first():
            flash(f"Barcode '{barcode}' is already assigned to another product.", "danger")
            return redirect(url_for("products.index"))
    else:
        while True:
            barcode = str(uuid.uuid4().int)[-12:].zfill(12)
            if not Product.query.filter_by(shop_id=shop_id, barcode=barcode).first():
                break

    category_id = request.form.get("category_id", type=int)
    description = (request.form.get("description") or "").strip()
    purchase_price = to_decimal(request.form.get("purchase_price"), "0")
    selling_price = to_decimal(request.form.get("selling_price"), "0")
    gst_rate = to_decimal(request.form.get("gst_rate"), "18")
    stock_qty = to_decimal(request.form.get("stock_qty"), "0")
    low_stock_threshold = to_decimal(request.form.get("low_stock_threshold"), "5")
    unit = (request.form.get("unit") or "PCS").strip().upper()[:24]

    if not name or not sku:
        flash("Product name and SKU are required.", "danger")
        return redirect(url_for("products.index"))

    if selling_price < Decimal("0") or purchase_price < Decimal("0"):
        flash("Prices cannot be negative.", "danger")
        return redirect(url_for("products.index"))

    if category_id:
        cat = Category.query.filter_by(id=category_id, shop_id=shop_id).first()
        if not cat:
            category_id = None

    dup_q = Product.query.filter_by(shop_id=shop_id, sku=sku)
    if product_id:
        dup_q = dup_q.filter(Product.id != product_id)
    if dup_q.first():
        flash(f"A product with SKU '{sku}' already exists in your shop.", "danger")
        return redirect(url_for("products.index"))

    if product_id:
        product = get_shop_record_or_404(Product, product_id)
        action = "product_updated"
    else:
        product = Product(shop_id=shop_id)
        db.session.add(product)
        action = "product_created"

    product.name = name
    product.sku = sku
    product.hsn_sac = hsn_sac
    product.barcode = barcode
    product.category_id = category_id
    product.description = description
    product.purchase_price = purchase_price
    product.selling_price = selling_price
    product.gst_rate = gst_rate
    product.stock_qty = stock_qty
    product.low_stock_threshold = low_stock_threshold
    product.unit = unit
    product.is_active = True

    db.session.flush()
    log_action(shop_id, current_user.id, action, "product", product.id, f"{product.sku} - {product.name}")
    db.session.commit()

    flash(f"Product '{product.name}' saved successfully.", "success")
    return redirect(url_for("products.index"))


@products_bp.route("/products/<int:product_id>/delete", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def delete_product(product_id: int):
    shop_id = current_shop_id()
    product = get_shop_record_or_404(Product, product_id)

    has_invoices = InvoiceItem.query.filter_by(shop_id=shop_id, product_id=product.id).first() is not None
    if has_invoices:
        product.is_active = False
        log_action(shop_id, current_user.id, "product_archived", "product", product.id, product.name)
        flash(f"Product '{product.name}' archived (referenced in past invoices).", "info")
    else:
        log_action(shop_id, current_user.id, "product_deleted", "product", product.id, product.name)
        db.session.delete(product)
        flash(f"Product '{product.name}' deleted.", "success")

    db.session.commit()
    return redirect(url_for("products.index"))


@products_bp.route("/categories/save", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def save_category():
    shop_id = current_shop_id()
    name = (request.form.get("name") or "").strip()
    description = (request.form.get("description") or "").strip()
    if not name:
        flash("Category name is required.", "danger")
        return redirect(url_for("products.index"))

    existing = Category.query.filter_by(shop_id=shop_id, name=name).first()
    if existing:
        flash(f"Category '{name}' already exists.", "warning")
        return redirect(url_for("products.index"))

    cat = Category(shop_id=shop_id, name=name, description=description)
    db.session.add(cat)
    db.session.flush()
    log_action(shop_id, current_user.id, "category_created", "category", cat.id, name)
    db.session.commit()
    flash(f"Category '{name}' added.", "success")
    return redirect(url_for("products.index"))


@products_bp.route("/api/products/search")
@login_required
def api_search():
    shop_id = current_shop_id()
    q = (request.args.get("q") or "").strip()
    query = Product.query.filter_by(shop_id=shop_id, is_active=True)
    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(Product.name.ilike(like), Product.sku.ilike(like), Product.barcode.ilike(like))
        )
    items = query.order_by(Product.name.asc()).limit(25).all()
    return jsonify({"products": [p.to_dict() for p in items]})


@products_bp.route("/api/products/barcode")
@login_required
def api_find_by_barcode():
    shop_id = current_shop_id()
    barcode = (request.args.get("barcode") or "").strip()
    if not barcode:
        return jsonify({"error": "Barcode is required."}), 400

    product = Product.query.filter_by(shop_id=shop_id, barcode=barcode, is_active=True).first()
    if not product:
        return jsonify({"error": "Product Not Found"}), 404

    return jsonify({"product": product.to_dict()})


@products_bp.route("/products/<int:product_id>/barcode-label")
@login_required
def barcode_label(product_id: int):
    shop_id = current_shop_id()
    product = get_shop_record_or_404(Product, product_id)

    if not product.barcode:
        barcode = str(uuid.uuid4().int)[-12:].zfill(12)
        while Product.query.filter_by(shop_id=shop_id, barcode=barcode).first():
            barcode = str(uuid.uuid4().int)[-12:].zfill(12)
        product.barcode = barcode
        db.session.commit()

    output = io.BytesIO()
    page = canvas.Canvas(output, pagesize=A4)
    width, height = A4

    barcode_code = code128.Code128(product.barcode, barWidth=0.35 * mm, barHeight=18 * mm)
    label_width = 80 * mm
    label_height = 30 * mm
    x = (width - label_width) / 2
    y = height - 55 * mm

    page.roundRect(x, y, label_width, label_height, 3 * mm, stroke=1, fill=0)
    page.setFont("Helvetica-Bold", 9)
    page.drawCentredString(width / 2, y + 24 * mm, product.name[:45])
    barcode_code.drawOn(page, width / 2 - 28 * mm, y + 9 * mm)
    page.setFont("Helvetica", 8)
    page.drawCentredString(width / 2, y + 3 * mm, f"{product.barcode}  |  {float(product.selling_price or 0):.2f}")

    page.showPage()
    page.save()
    output.seek(0)
    return send_file(output, mimetype="application/pdf", as_attachment=True, download_name=f"barcode-{product.sku}.pdf")
