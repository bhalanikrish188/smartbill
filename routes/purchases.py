from datetime import date
from decimal import Decimal
from uuid import uuid4

from flask import Blueprint, jsonify, request
from flask_login import current_user

from extensions import db
from models.catalog import Product, StockTransaction
from models.purchases import (
    PurchaseInvoice,
    PurchaseItem,
    Supplier,
    SupplierLedger,
    SupplierPayment,
)
from models.user import User
from services.audit_service import log_action
from services.invoice_calc import money, to_decimal
from services.tenant import current_shop_id, get_shop_record_or_404, role_required

purchases_bp = Blueprint("purchases", __name__, url_prefix="/api/purchases")


def _supplier_balance(shop_id: int, supplier_id: int) -> Decimal:
    debit = (
        db.session.query(db.func.coalesce(db.func.sum(SupplierLedger.debit_amount), 0))
        .filter_by(shop_id=shop_id, supplier_id=supplier_id)
        .scalar()
    )
    credit = (
        db.session.query(db.func.coalesce(db.func.sum(SupplierLedger.credit_amount), 0))
        .filter_by(shop_id=shop_id, supplier_id=supplier_id)
        .scalar()
    )
    return money(debit) - money(credit)


def _append_supplier_ledger(
    shop_id: int,
    supplier: Supplier,
    entry_type: str,
    amount: Decimal,
    description: str,
    transaction_date: date,
    purchase_invoice: PurchaseInvoice | None,
    transaction_key: str,
) -> SupplierLedger:
    existing = SupplierLedger.query.filter_by(
        shop_id=shop_id, transaction_key=transaction_key
    ).first()
    if existing:
        return existing
    amount = money(amount)
    balance = _supplier_balance(shop_id, supplier.id)
    balance = balance + amount if entry_type == "debit" else balance - amount
    row = SupplierLedger(
        shop_id=shop_id,
        supplier_id=supplier.id,
        purchase_invoice_id=purchase_invoice.id if purchase_invoice else None,
        transaction_key=transaction_key,
        transaction_date=transaction_date,
        entry_type=entry_type,
        description=description,
        debit_amount=amount if entry_type == "debit" else Decimal("0"),
        credit_amount=amount if entry_type == "credit" else Decimal("0"),
        balance_after=money(balance),
        created_by_user_id=current_user.id,
    )
    db.session.add(row)
    db.session.flush()
    supplier.outstanding_balance = money(balance)
    return row


def _purchase_number(shop_id: int) -> str:
    prefix = f"PUR-{date.today():%Y%m}"
    index = 1
    while PurchaseInvoice.query.filter_by(
        shop_id=shop_id, purchase_number=f"{prefix}-{index:05d}"
    ).first():
        index += 1
    return f"{prefix}-{index:05d}"


@purchases_bp.route("/suppliers", methods=["GET"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def suppliers():
    rows = Supplier.query.filter_by(shop_id=current_shop_id()).order_by(
        Supplier.name.asc()
    ).all()
    return jsonify({"suppliers": [
        {
            "id": row.id,
            "name": row.name,
            "phone": row.phone,
            "email": row.email,
            "gstin": row.gstin,
            "outstanding_balance": float(row.outstanding_balance),
            "status": row.status,
        }
        for row in rows
    ]})


@purchases_bp.route("/suppliers", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def save_supplier():
    shop_id = current_shop_id()
    data = request.get_json(silent=True) or {}
    supplier_id = data.get("supplier_id")
    name = (data.get("name") or "").strip()
    phone = (data.get("phone") or "").strip()
    if not name or not phone:
        return jsonify({"error": "Supplier name and phone are required."}), 400

    duplicate = Supplier.query.filter_by(shop_id=shop_id, phone=phone)
    if supplier_id:
        duplicate = duplicate.filter(Supplier.id != int(supplier_id))
    if duplicate.first():
        return jsonify({"error": "A supplier with this phone already exists."}), 409

    if supplier_id:
        supplier = get_shop_record_or_404(Supplier, int(supplier_id))
        action = "supplier_updated"
    else:
        supplier = Supplier(shop_id=shop_id)
        db.session.add(supplier)
        action = "supplier_created"

    supplier.name = name
    supplier.phone = phone
    supplier.email = (data.get("email") or "").strip()
    supplier.address = (data.get("address") or "").strip()
    supplier.gstin = (data.get("gstin") or "").strip().upper()
    supplier.pan = (data.get("pan") or "").strip().upper()
    supplier.status = "inactive" if data.get("status") == "inactive" else "active"
    db.session.flush()
    log_action(shop_id, current_user.id, action, "supplier", supplier.id, supplier.name)
    db.session.commit()
    return jsonify({"supplier_id": supplier.id, "message": "Supplier saved."}), 201


@purchases_bp.route("/invoices", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def save_purchase():
    shop_id = current_shop_id()
    data = request.get_json(silent=True) or {}
    supplier = get_shop_record_or_404(Supplier, int(data.get("supplier_id") or 0))
    raw_items = data.get("items") or []
    if not raw_items:
        return jsonify({"error": "At least one purchase item is required."}), 400

    purchase = PurchaseInvoice(
        shop_id=shop_id,
        supplier_id=supplier.id,
        created_by_user_id=current_user.id,
        purchase_number=_purchase_number(shop_id),
        purchase_date=date.today(),
        status="finalized",
        notes=(data.get("notes") or "").strip(),
    )
    db.session.add(purchase)
    db.session.flush()

    subtotal = Decimal("0")
    tax_total = Decimal("0")
    for row in raw_items:
        product = None
        product_id = row.get("product_id")
        if product_id:
            product = get_shop_record_or_404(Product, int(product_id))
        quantity = to_decimal(row.get("quantity"), "0").quantize(Decimal("0.001"))
        unit_price = money(to_decimal(row.get("unit_price"), "0"))
        gst_rate = money(to_decimal(row.get("gst_rate"), "0"))
        if quantity <= 0 or unit_price < 0:
            return jsonify({"error": "Purchase quantity and price are invalid."}), 400
        taxable = money(quantity * unit_price)
        tax = money(taxable * gst_rate / Decimal("100"))
        line_total = money(taxable + tax)
        subtotal += taxable
        tax_total += tax
        db.session.add(PurchaseItem(
            shop_id=shop_id,
            purchase_invoice_id=purchase.id,
            product_id=product.id if product else None,
            product_name_snapshot=product.name if product else (row.get("product_name") or "").strip(),
            sku_snapshot=product.sku if product else (row.get("sku") or "").strip(),
            quantity=quantity,
            unit_price=unit_price,
            gst_rate=gst_rate,
            taxable_value=taxable,
            tax_total=tax,
            line_total=line_total,
        ))
        if product:
            previous = money(product.stock_qty)
            product.stock_qty = money(previous + quantity)
            db.session.add(StockTransaction(
                shop_id=shop_id,
                product_id=product.id,
                transaction_key=f"purchase-{purchase.id}-{product.id}-{uuid4().hex}",
                transaction_type="purchase_in",
                quantity=quantity,
                previous_quantity=previous,
                new_quantity=money(product.stock_qty),
                reference_type="purchase_invoice",
                reference_id=purchase.id,
                notes=f"Purchase {purchase.purchase_number}",
                created_by_user_id=current_user.id,
            ))

    paid = money(to_decimal(data.get("paid_amount"), "0"))
    if paid < 0:
        return jsonify({"error": "Paid amount cannot be negative."}), 400
    purchase.subtotal = money(subtotal)
    purchase.tax_total = money(tax_total)
    purchase.grand_total = money(subtotal + tax_total)
    purchase.paid_amount = min(paid, purchase.grand_total)
    purchase.balance_due = money(purchase.grand_total - purchase.paid_amount)
    db.session.flush()

    _append_supplier_ledger(
        shop_id,
        supplier,
        "debit",
        purchase.grand_total,
        f"Purchase {purchase.purchase_number}",
        purchase.purchase_date,
        purchase,
        f"purchase-debit-{purchase.id}",
    )
    if purchase.paid_amount > 0:
        db.session.add(SupplierPayment(
            shop_id=shop_id,
            supplier_id=supplier.id,
            purchase_invoice_id=purchase.id,
            transaction_key=f"purchase-payment-{purchase.id}",
            amount=purchase.paid_amount,
            payment_method=(data.get("payment_method") or "cash"),
            reference_number=(data.get("reference_number") or "").strip(),
            recorded_by_user_id=current_user.id,
        ))
        _append_supplier_ledger(
            shop_id,
            supplier,
            "credit",
            purchase.paid_amount,
            f"Payment for {purchase.purchase_number}",
            purchase.purchase_date,
            purchase,
            f"purchase-payment-{purchase.id}",
        )

    log_action(
        shop_id,
        current_user.id,
        "purchase_invoice_created",
        "purchase_invoice",
        purchase.id,
        purchase.purchase_number,
    )
    db.session.commit()
    return jsonify({
        "purchase_id": purchase.id,
        "purchase_number": purchase.purchase_number,
        "grand_total": float(purchase.grand_total),
    }), 201


@purchases_bp.route("/invoices/<int:purchase_id>/payment", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def purchase_payment(purchase_id: int):
    shop_id = current_shop_id()
    purchase = get_shop_record_or_404(PurchaseInvoice, purchase_id)
    supplier = get_shop_record_or_404(Supplier, purchase.supplier_id)
    data = request.get_json(silent=True) or {}
    amount = money(to_decimal(data.get("amount"), "0"))
    if amount <= 0 or amount > money(purchase.balance_due):
        return jsonify({"error": "Payment amount is invalid."}), 400
    transaction_key = f"purchase-payment-{purchase.id}-{uuid4().hex}"
    db.session.add(SupplierPayment(
        shop_id=shop_id,
        supplier_id=supplier.id,
        purchase_invoice_id=purchase.id,
        transaction_key=transaction_key,
        amount=amount,
        payment_method=(data.get("payment_method") or "cash"),
        reference_number=(data.get("reference_number") or "").strip(),
        recorded_by_user_id=current_user.id,
    ))
    _append_supplier_ledger(
        shop_id,
        supplier,
        "credit",
        amount,
        f"Payment for {purchase.purchase_number}",
        date.today(),
        purchase,
        transaction_key,
    )
    purchase.paid_amount = money(purchase.paid_amount + amount)
    purchase.balance_due = money(purchase.grand_total - purchase.paid_amount)
    db.session.commit()
    return jsonify({"message": "Supplier payment recorded."})
