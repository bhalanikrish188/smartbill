import csv
import io
import uuid
from decimal import Decimal

from flask import Blueprint, Response, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from sqlalchemy import func, or_

from extensions import db
from models.billing import Invoice, InvoiceItem
from models.catalog import Product
from models.returns import ReturnExchange, ReturnExchangeItem
from models.user import User
from services.audit_service import log_action
from services.tenant import current_shop_id, get_shop_record_or_404, role_required

returns_bp = Blueprint("returns", __name__)

REASONS = ["Damaged Product", "Wrong Product", "Defective Product", "Customer Request", "Other"]
REFUND_METHODS = ["cash", "upi", "bank_transfer", "store_credit"]


def money(value):
    try:
        return Decimal(str(value or 0)).quantize(Decimal("0.01"))
    except Exception:
        return Decimal("0.00")


def new_return_id():
    return f"RET-{uuid.uuid4().hex[:10].upper()}"


def new_exchange_id():
    return f"EXC-{uuid.uuid4().hex[:10].upper()}"


@returns_bp.route("/returns")
@login_required
def dashboard():
    shop_id = current_shop_id()
    records = ReturnExchange.query.filter_by(shop_id=shop_id).all()
    stats = {
        "returns": sum(1 for r in records if r.record_type == "return"),
        "exchanges": sum(1 for r in records if r.record_type == "exchange"),
        "returned_amount": sum((r.returned_amount or 0 for r in records), Decimal("0")),
        "refund_amount": sum((r.refund_amount or 0 for r in records), Decimal("0")),
    }
    recent = ReturnExchange.query.filter_by(shop_id=shop_id).order_by(ReturnExchange.created_at.desc()).limit(10).all()
    return render_template("returns/dashboard.html", stats=stats, recent=recent)


@returns_bp.route("/returns/all")
@login_required
def index():
    shop_id = current_shop_id()
    q = (request.args.get("q") or "").strip()
    record_type = (request.args.get("type") or "all").strip()
    query = ReturnExchange.query.filter_by(shop_id=shop_id)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(ReturnExchange.return_id.ilike(like), ReturnExchange.exchange_id.ilike(like)))
    if record_type in ("return", "exchange"):
        query = query.filter_by(record_type=record_type)
    records = query.order_by(ReturnExchange.created_at.desc()).paginate(page=max(1, request.args.get("page", 1, type=int)), per_page=15, error_out=False)
    return render_template("returns/index.html", records=records, q=q, record_type=record_type)


@returns_bp.route("/returns/new")
@login_required
def new_record():
    shop_id = current_shop_id()
    invoices = Invoice.query.filter_by(shop_id=shop_id, status=Invoice.STATUS_FINALIZED).order_by(Invoice.invoice_date.desc()).limit(200).all()
    products = Product.query.filter_by(shop_id=shop_id, is_active=True).order_by(Product.name.asc()).all()
    return render_template("returns/form.html", invoices=invoices, products=products, reasons=REASONS, refund_methods=REFUND_METHODS)


@returns_bp.route("/returns/invoice/<int:invoice_id>/items")
@login_required
def invoice_items(invoice_id: int):
    invoice = get_shop_record_or_404(Invoice, invoice_id)
    items = []
    for item in invoice.items:
        already_returned = db.session.query(func.coalesce(func.sum(ReturnExchangeItem.quantity), 0)).join(ReturnExchange, ReturnExchange.id == ReturnExchangeItem.record_id).filter(ReturnExchange.shop_id == current_shop_id(), ReturnExchange.status != "cancelled", ReturnExchangeItem.invoice_item_id == item.id).scalar()
        remaining = max(Decimal("0"), money(item.quantity) - money(already_returned))
        if remaining > 0:
            items.append({"id": item.id, "product_id": item.product_id, "name": item.product_name_snapshot, "quantity": float(remaining), "unit_price": float(item.unit_price), "line_total": float(item.line_total)})
    return {"invoice_number": invoice.invoice_number, "customer_id": invoice.customer_id, "customer_name": invoice.display_customer_name, "items": items}


@returns_bp.route("/returns/save", methods=["POST"])
@login_required
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER, User.ROLE_CASHIER)
def save():
    shop_id = current_shop_id()
    invoice_id = request.form.get("invoice_id", type=int)
    reason = (request.form.get("reason") or "").strip()
    record_type = "exchange" if request.form.get("record_type") == "exchange" else "return"
    refund_method = (request.form.get("refund_method") or "cash").strip()
    if refund_method not in REFUND_METHODS:
        refund_method = "cash"
    if not invoice_id or reason not in REASONS:
        flash("Select an invoice and return reason.", "danger")
        return redirect(url_for("returns.new_record"))

    invoice = get_shop_record_or_404(Invoice, invoice_id)
    if invoice.status == Invoice.STATUS_CANCELLED:
        flash("Cancelled invoices cannot be processed for return or exchange.", "danger")
        return redirect(url_for("returns.new_record"))

    record = ReturnExchange(
        shop_id=shop_id,
        return_id=new_return_id(),
        exchange_id=new_exchange_id() if record_type == "exchange" else None,
        invoice_id=invoice.id,
        customer_id=invoice.customer_id,
        record_type=record_type,
        reason=reason,
        refund_method=refund_method,
        notes=(request.form.get("notes") or "").strip(),
        created_by_user_id=current_user.id,
    )
    db.session.add(record)
    db.session.flush()

    returned_amount = Decimal("0")
    exchange_amount = Decimal("0")
    invoice_item_ids = request.form.getlist("invoice_item_id")

    try:
        for idx, invoice_item_id_raw in enumerate(invoice_item_ids):
            invoice_item_id = int(invoice_item_id_raw)
            qty = money(request.form.getlist("quantity")[idx])
            if qty <= 0:
                continue
            item = db.session.get(InvoiceItem, invoice_item_id)
            if not item or item.shop_id != shop_id or item.invoice_id != invoice.id:
                raise ValueError("One of the selected invoice items is invalid.")

            already = db.session.query(func.coalesce(func.sum(ReturnExchangeItem.quantity), 0)).join(ReturnExchange, ReturnExchange.id == ReturnExchangeItem.record_id).filter(ReturnExchange.shop_id == shop_id, ReturnExchangeItem.invoice_item_id == item.id).scalar()
            remaining = money(item.quantity) - money(already)
            if qty > remaining:
                raise ValueError(f"Cannot return more than the remaining purchased quantity for '{item.product_name_snapshot}'.")

            condition = (request.form.getlist("condition")[idx] if len(request.form.getlist("condition")) > idx else "resalable")
            if condition not in ("resalable", "damaged", "defective", "hold"):
                condition = "resalable"
            if money(item.quantity) > 0:
                item_amount = money(money(item.line_total) * qty / money(item.quantity))
            else:
                item_amount = money(qty * money(item.unit_price))
            returned_amount += item_amount

            exchange_product_id = None
            exchange_qty = Decimal("0")
            exchange_price = Decimal("0")
            exchange_item_amount = Decimal("0")
            if record_type == "exchange":
                exchange_ids = request.form.getlist("exchange_product_id")
                exchange_qties = request.form.getlist("exchange_quantity")
                exchange_product_id = int(exchange_ids[idx]) if idx < len(exchange_ids) and exchange_ids[idx] else None
                exchange_qty = money(exchange_qties[idx]) if idx < len(exchange_qties) else Decimal("0")
                if exchange_product_id and exchange_qty > 0:
                    exchange_product = db.session.get(Product, exchange_product_id)
                    if not exchange_product or exchange_product.shop_id != shop_id or not exchange_product.is_active:
                        raise ValueError("One of the selected exchange products is invalid.")
                    if money(exchange_product.stock_qty) < exchange_qty:
                        raise ValueError(f"Insufficient stock for exchange product '{exchange_product.name}'.")
                    exchange_price = money(exchange_product.selling_price)
                    exchange_gross = exchange_qty * exchange_price
                    exchange_item_amount = money(exchange_gross * (Decimal("1") + money(exchange_product.gst_rate) / Decimal("100")))
                    exchange_amount += exchange_item_amount
                    exchange_product.stock_qty = money(exchange_product.stock_qty) - exchange_qty

            result_item = ReturnExchangeItem(
                shop_id=shop_id, record_id=record.id, invoice_item_id=item.id,
                product_id=item.product_id, quantity=qty, condition=condition,
                unit_price=money(item.unit_price), returned_amount=item_amount,
                exchange_product_id=exchange_product_id, exchange_quantity=exchange_qty,
                exchange_unit_price=exchange_price, exchange_amount=exchange_item_amount,
            )
            db.session.add(result_item)

            if item.product_id:
                returned_product = db.session.get(Product, item.product_id)
                if returned_product and returned_product.shop_id == shop_id and condition == "resalable":
                    returned_product.stock_qty = money(returned_product.stock_qty) + qty

        if returned_amount <= 0:
            raise ValueError("Please select at least one returned product quantity.")

        additional_payment = max(Decimal("0"), exchange_amount - returned_amount) if record_type == "exchange" else Decimal("0")
        refund_amount = max(Decimal("0"), returned_amount - exchange_amount) if record_type == "exchange" else returned_amount
        record.returned_amount = returned_amount
        record.exchange_amount = exchange_amount
        record.additional_payment = additional_payment
        record.refund_amount = refund_amount

        db.session.flush()
        log_action(shop_id, current_user.id, "return_exchange_created", "return_exchange", record.id, record.return_id)
        db.session.commit()
    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), "danger")
        return redirect(url_for("returns.new_record") + f"?invoice_id={invoice_id}")

    flash("Return/Exchange saved and stock updated.", "success")
    return redirect(url_for("returns.detail", record_id=record.id))


@returns_bp.route("/returns/<int:record_id>")
@login_required
def detail(record_id: int):
    record = get_shop_record_or_404(ReturnExchange, record_id)
    items = record.items.all()
    return render_template("returns/detail.html", record=record, items=items)


@returns_bp.route("/returns/<int:record_id>/delete", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def delete(record_id: int):
    record = get_shop_record_or_404(ReturnExchange, record_id)
    if record.status == "cancelled":
        flash("This return/exchange is already cancelled.", "warning")
        return redirect(url_for("returns.detail", record_id=record.id))
    for item in record.items:
        if item.product_id and item.condition == "resalable":
            returned_product = db.session.get(Product, item.product_id)
            if returned_product:
                returned_product.stock_qty = money(returned_product.stock_qty) - money(item.quantity)
        if item.exchange_product_id:
            exchange_product = db.session.get(Product, item.exchange_product_id)
            if exchange_product:
                exchange_product.stock_qty = money(exchange_product.stock_qty) + money(item.exchange_quantity)
    record.status = "cancelled"
    log_action(current_shop_id(), current_user.id, "return_exchange_cancelled", "return_exchange", record.id, record.return_id)
    db.session.commit()
    flash("Return/Exchange cancelled and stock movements reversed.", "success")
    return redirect(url_for("returns.index"))


@returns_bp.route("/returns/<int:record_id>/pdf")
@login_required
def receipt_pdf(record_id: int):
    record = get_shop_record_or_404(ReturnExchange, record_id)
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=A4)
    w, h = A4
    pdf.setFont("Helvetica-Bold", 18)
    title = "EXCHANGE INVOICE" if record.record_type == "exchange" else "RETURN RECEIPT"
    pdf.drawCentredString(w / 2, h - 70, title)
    pdf.setFont("Helvetica", 10)
    pdf.drawString(60, h - 110, f"Record: {record.return_id}")
    if record.exchange_id:
        pdf.drawString(60, h - 125, f"Exchange ID: {record.exchange_id}")
    pdf.drawString(60, h - 140, f"Invoice: {record.invoice_id}")
    pdf.drawString(60, h - 155, f"Reason: {record.reason}")
    y = h - 190
    pdf.setFont("Helvetica-Bold", 10)
    pdf.drawString(60, y, "Returned Item")
    pdf.drawString(330, y, "Qty")
    pdf.drawString(390, y, "Amount")
    y -= 22
    pdf.setFont("Helvetica", 9)
    for item in record.items:
        product = db.session.get(Product, item.product_id)
        pdf.drawString(60, y, product.name if product else "Returned Product")
        pdf.drawRightString(355, y, str(item.quantity))
        pdf.drawRightString(450, y, f"₹{item.returned_amount:.2f}")
        y -= 18
    y -= 20
    pdf.setFont("Helvetica-Bold", 11)
    pdf.drawString(60, y, f"Returned Amount: ₹{record.returned_amount:.2f}")
    y -= 20
    if record.record_type == "exchange":
        pdf.drawString(60, y, f"Exchange Amount: ₹{record.exchange_amount:.2f}")
        y -= 20
        pdf.drawString(60, y, f"Additional Payment: ₹{record.additional_payment:.2f}")
        y -= 20
        pdf.drawString(60, y, f"Refund Amount: ₹{record.refund_amount:.2f}")
    else:
        pdf.drawString(60, y, f"Refund Method: {record.refund_method.replace('_', ' ').title()}")
    pdf.showPage()
    pdf.save()
    output.seek(0)
    filename = f"{record.return_id}-receipt.pdf"
    return send_file(output, mimetype="application/pdf", as_attachment=True, download_name=filename)


@returns_bp.route("/returns/export/csv")
@login_required
def export_csv():
    records = ReturnExchange.query.filter_by(shop_id=current_shop_id()).order_by(ReturnExchange.created_at.desc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Return ID", "Exchange ID", "Type", "Invoice", "Reason", "Returned Amount", "Exchange Amount", "Additional Payment", "Refund", "Refund Method", "Date"])
    for record in records:
        writer.writerow([record.return_id, record.exchange_id or "", record.record_type, record.invoice.invoice_number if record.invoice_id else "", record.reason, record.returned_amount, record.exchange_amount, record.additional_payment, record.refund_amount, record.refund_method, record.created_at.strftime("%Y-%m-%d")])
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": "attachment; filename=returns-and-exchanges.csv"})
