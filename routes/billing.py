from datetime import date
from decimal import Decimal
from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from config import INDIAN_STATES
from extensions import db
from models.billing import Invoice, InvoiceItem, Payment
from models.catalog import Product
from models.customer import Customer
from models.shop import Shop
from services.audit_service import log_action
from services.invoice_calc import allocate_invoice_number, calculate_invoice_totals, money, to_decimal
from services.pdf_service import TEMPLATE_CHOICES, generate_invoice_pdf
from services.tenant import current_shop_id, get_shop_record_or_404

billing_bp = Blueprint("billing", __name__)


@billing_bp.route("/billing/new")
@billing_bp.route("/billing/draft/<int:invoice_id>")
@login_required
def create(invoice_id: int | None = None):
    shop_id = current_shop_id()
    shop = db.session.get(Shop, shop_id)
    customers = Customer.query.filter_by(shop_id=shop_id).order_by(Customer.name.asc()).all()
    products = (
        Product.query.filter_by(shop_id=shop_id, is_active=True)
        .order_by(Product.name.asc())
        .limit(100)
        .all()
    )

    draft = None
    if invoice_id is not None:
        draft = get_shop_record_or_404(Invoice, invoice_id)
        if draft.is_locked:
            flash("Finalized or cancelled invoices are immutable and cannot be edited.", "warning")
            return redirect(url_for("invoices.detail", invoice_id=draft.id))

    return render_template(
        "billing/create.html",
        shop=shop,
        customers=customers,
        products=[p.to_dict() for p in products],
        states=INDIAN_STATES,
        templates=TEMPLATE_CHOICES,
        draft=draft,
        today_str=date.today().isoformat(),
    )


@billing_bp.route("/api/billing/calculate", methods=["POST"])
@login_required
def api_calculate():
    shop_id = current_shop_id()
    shop = db.session.get(Shop, shop_id)
    data = request.get_json(silent=True) or {}
    raw_items = data.get("items") or []
    if not raw_items:
        return jsonify({"error": "Add at least one item to calculate totals."}), 400

    supply_type = data.get("supply_type", "intra_state")
    rounding_mode = shop.settings.rounding_mode if shop.settings else "nearest"
    try:
        calc = calculate_invoice_totals(
            raw_items=raw_items,
            supply_type=supply_type,
            bill_discount_type=data.get("bill_discount_type", "flat"),
            bill_discount_value=data.get("bill_discount_value", 0),
            rounding_mode=rounding_mode,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify({
        "subtotal": float(calc.subtotal),
        "item_discount_total": float(calc.item_discount_total),
        "bill_discount_amount": float(calc.bill_discount_amount),
        "taxable_amount": float(calc.taxable_amount),
        "cgst_amount": float(calc.cgst_amount),
        "sgst_amount": float(calc.sgst_amount),
        "igst_amount": float(calc.igst_amount),
        "tax_total": float(calc.tax_total),
        "round_off": float(calc.round_off),
        "grand_total": float(calc.grand_total),
    })


@billing_bp.route("/api/billing/save", methods=["POST"])
@login_required
def api_save_invoice():
    shop_id = current_shop_id()
    shop = db.session.get(Shop, shop_id)
    data = request.get_json(silent=True) or {}

    draft_id = data.get("draft_id")
    action_mode = data.get("action", "finalize")  # "draft" or "finalize"
    if action_mode not in ("draft", "finalize"):
        return jsonify({"error": "Invalid invoice action."}), 400

    customer_id = data.get("customer_id")
    if not customer_id:
        return jsonify({"error": "Please select or create a customer."}), 400
    customer = Customer.query.filter_by(id=int(customer_id), shop_id=shop_id).first()
    if not customer:
        return jsonify({"error": "Selected customer does not belong to your shop."}), 404

    raw_items = data.get("items") or []
    if not raw_items:
        return jsonify({"error": "Please add at least one product to the invoice."}), 400

    # Resolve & verify every product belongs to current shop
    verified_items = []
    product_map: dict[int, Product] = {}
    for row in raw_items:
        pid = row.get("product_id")
        if pid:
            product = Product.query.filter_by(id=int(pid), shop_id=shop_id, is_active=True).first()
            if not product:
                return jsonify({"error": "One of the selected products does not exist in your shop."}), 404
            product_map[product.id] = product
            verified_items.append({
                "product_id": product.id,
                "product_name": product.name,
                "sku": product.sku,
                "unit": product.unit,
                "quantity": row.get("quantity", 1),
                "unit_price": row.get("unit_price", product.selling_price),
                "discount_type": row.get("discount_type", "flat"),
                "discount_value": row.get("discount_value", 0),
                "gst_rate": row.get("gst_rate", product.gst_rate),
            })
        else:
            name = (row.get("product_name") or "").strip()
            if not name:
                return jsonify({"error": "Item name is required."}), 400
            verified_items.append({
                "product_id": None,
                "product_name": name,
                "sku": row.get("sku", ""),
                "unit": row.get("unit", "PCS"),
                "quantity": row.get("quantity", 1),
                "unit_price": row.get("unit_price", 0),
                "discount_type": row.get("discount_type", "flat"),
                "discount_value": row.get("discount_value", 0),
                "gst_rate": row.get("gst_rate", 0),
            })

    # Determine supply type (auto IGST if inter-state and setting enabled)
    supply_type = data.get("supply_type")
    if supply_type not in ("intra_state", "inter_state"):
        if shop.settings and shop.settings.enable_igst_auto and customer.state_code and customer.state_code != shop.state_code:
            supply_type = "inter_state"
        else:
            supply_type = "intra_state"

    rounding_mode = shop.settings.rounding_mode if shop.settings else "nearest"
    try:
        calc = calculate_invoice_totals(
            raw_items=verified_items,
            supply_type=supply_type,
            bill_discount_type=data.get("bill_discount_type", "flat"),
            bill_discount_value=data.get("bill_discount_value", 0),
            rounding_mode=rounding_mode,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    # Verify stock when finalizing
    if action_mode == "finalize":
        qty_needed: dict[int, Decimal] = {}
        for item in calc.items:
            if item.product_id:
                qty_needed[item.product_id] = qty_needed.get(item.product_id, Decimal("0")) + item.quantity
        for pid, req_qty in qty_needed.items():
            prod = product_map[pid]
            if Decimal(str(prod.stock_qty)) < req_qty:
                return jsonify({
                    "error": f"Insufficient stock for '{prod.name}'. Available: {prod.stock_qty} {prod.unit}, Requested: {req_qty}."
                }), 400

    inv_date_str = (data.get("invoice_date") or "").strip()
    try:
        inv_date = date.fromisoformat(inv_date_str) if inv_date_str else date.today()
    except ValueError:
        inv_date = date.today()

    template_name = data.get("template_name") or (
        shop.settings.default_template if shop.settings else "professional_gst"
    )
    if template_name not in dict(TEMPLATE_CHOICES):
        template_name = "professional_gst"

    payment_method = data.get("payment_method", Payment.METHOD_CASH)
    if payment_method not in Payment.VALID_METHODS:
        payment_method = Payment.METHOD_CASH

    paid_input = money(to_decimal(data.get("paid_amount"), "0"))
    if payment_method == Payment.METHOD_CREDIT:
        paid_input = Decimal("0.00")
    if paid_input < Decimal("0"):
        return jsonify({"error": "Paid amount cannot be negative."}), 400
    if paid_input > calc.grand_total:
        paid_input = calc.grand_total

    if draft_id:
        invoice = Invoice.query.filter_by(id=int(draft_id), shop_id=shop_id).first()
        if not invoice:
            return jsonify({"error": "Draft invoice not found."}), 404
        if invoice.is_locked:
            return jsonify({"error": "Finalized or cancelled invoices cannot be modified."}), 409
        InvoiceItem.query.filter_by(invoice_id=invoice.id, shop_id=shop_id).delete()
    else:
        inv_number = allocate_invoice_number(shop_id)
        invoice = Invoice(
            shop_id=shop_id,
            created_by_user_id=current_user.id,
            invoice_number=inv_number,
        )
        db.session.add(invoice)

    invoice.customer_id = customer.id
    invoice.invoice_date = inv_date
    invoice.template_name = template_name
    invoice.supply_type = calc.supply_type
    invoice.bill_discount_type = calc.bill_discount_type
    invoice.bill_discount_value = calc.bill_discount_value
    invoice.subtotal = calc.subtotal
    invoice.item_discount_total = calc.item_discount_total
    invoice.bill_discount_amount = calc.bill_discount_amount
    invoice.taxable_amount = calc.taxable_amount
    invoice.cgst_amount = calc.cgst_amount
    invoice.sgst_amount = calc.sgst_amount
    invoice.igst_amount = calc.igst_amount
    invoice.tax_total = calc.tax_total
    invoice.round_off = calc.round_off
    invoice.grand_total = calc.grand_total
    invoice.payment_notes = (data.get("payment_notes") or "").strip()
    invoice.invoice_notes = (data.get("invoice_notes") or "").strip()

    if action_mode == "draft":
        invoice.status = Invoice.STATUS_DRAFT
        invoice.payment_status = Invoice.PAY_UNPAID
        invoice.paid_amount = Decimal("0.00")
        invoice.balance_due = calc.grand_total
    else:
        invoice.status = Invoice.STATUS_FINALIZED
        invoice.paid_amount = paid_input
        invoice.balance_due = money(calc.grand_total - paid_input)
        if invoice.balance_due == Decimal("0.00"):
            invoice.payment_status = Invoice.PAY_PAID
        elif paid_input > Decimal("0.00"):
            invoice.payment_status = Invoice.PAY_PARTIAL
        else:
            invoice.payment_status = Invoice.PAY_UNPAID

    db.session.flush()

    for item in calc.items:
        db.session.add(
            InvoiceItem(
                shop_id=shop_id,
                invoice_id=invoice.id,
                product_id=item.product_id,
                product_name_snapshot=item.product_name,
                sku_snapshot=item.sku,
                unit_snapshot=item.unit,
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount_type=item.discount_type,
                discount_value=item.discount_value,
                discount_amount=item.discount_amount,
                taxable_value=item.taxable_value,
                gst_rate=item.gst_rate,
                cgst_amount=item.cgst_amount,
                sgst_amount=item.sgst_amount,
                igst_amount=item.igst_amount,
                line_total=item.line_total,
            )
        )

    if action_mode == "finalize":
        # Deduct inventory
        for item in calc.items:
            if item.product_id and item.product_id in product_map:
                prod = product_map[item.product_id]
                prod.stock_qty = Decimal(str(prod.stock_qty)) - item.quantity

        # Record initial payment if any
        if paid_input > Decimal("0.00"):
            db.session.add(
                Payment(
                    shop_id=shop_id,
                    invoice_id=invoice.id,
                    customer_id=customer.id,
                    recorded_by_user_id=current_user.id,
                    amount=paid_input,
                    payment_method=payment_method,
                    reference_number=(data.get("payment_reference") or "").strip(),
                    notes=invoice.payment_notes,
                )
            )

        # Update customer's outstanding balance
        if invoice.balance_due > Decimal("0.00"):
            customer.outstanding_balance = money(Decimal(str(customer.outstanding_balance or 0)) + invoice.balance_due)

        db.session.flush()
        pdf_path = generate_invoice_pdf(invoice, invoice.template_name)
        invoice.pdf_path = str(pdf_path)

    log_action(
        shop_id,
        current_user.id,
        f"invoice_{action_mode}",
        "invoice",
        invoice.id,
        f"{invoice.invoice_number} | Total: {invoice.grand_total}",
    )
    db.session.commit()

    return jsonify({
        "message": f"Invoice {invoice.invoice_number} {'saved as draft' if action_mode == 'draft' else 'finalized successfully'}.",
        "invoice_id": invoice.id,
        "invoice_number": invoice.invoice_number,
        "redirect_url": url_for("invoices.detail", invoice_id=invoice.id),
    }), 201
