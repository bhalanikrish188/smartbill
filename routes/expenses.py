from datetime import date
from decimal import Decimal
from uuid import uuid4

from flask import Blueprint, jsonify, request
from flask_login import current_user

from extensions import db
from models.expenses import (
    BankTransaction,
    CashbookTransaction,
    CashRegister,
    Expense,
    ExpenseCategory,
)
from models.user import User
from services.audit_service import log_action
from services.invoice_calc import money, to_decimal
from services.tenant import current_shop_id, get_shop_record_or_404, role_required

expenses_bp = Blueprint("expenses", __name__, url_prefix="/api/expenses")


@expenses_bp.route("/categories", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def save_category():
    shop_id = current_shop_id()
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify({"error": "Category name is required."}), 400
    existing = ExpenseCategory.query.filter_by(shop_id=shop_id, name=name).first()
    if existing:
        return jsonify({"error": "This expense category already exists."}), 409
    category = ExpenseCategory(
        shop_id=shop_id,
        name=name,
        description=(data.get("description") or "").strip(),
    )
    db.session.add(category)
    db.session.flush()
    log_action(shop_id, current_user.id, "expense_category_created", "expense_category", category.id, name)
    db.session.commit()
    return jsonify({"category_id": category.id}), 201


@expenses_bp.route("", methods=["GET"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def index():
    rows = Expense.query.filter_by(shop_id=current_shop_id()).order_by(
        Expense.expense_date.desc(), Expense.id.desc()
    ).all()
    return jsonify({"expenses": [
        {
            "id": row.id,
            "expense_number": row.expense_number,
            "expense_date": row.expense_date.isoformat(),
            "amount": float(row.amount),
            "tax_amount": float(row.tax_amount),
            "payment_method": row.payment_method,
            "vendor_name": row.vendor_name,
            "description": row.description,
            "status": row.status,
        }
        for row in rows
    ]})


@expenses_bp.route("", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def save_expense():
    shop_id = current_shop_id()
    data = request.get_json(silent=True) or {}
    amount = money(to_decimal(data.get("amount"), "0"))
    if amount <= 0:
        return jsonify({"error": "Expense amount must be greater than zero."}), 400
    category_id = data.get("category_id")
    category = None
    if category_id:
        category = get_shop_record_or_404(ExpenseCategory, int(category_id))
    expense = Expense(
        shop_id=shop_id,
        category_id=category.id if category else None,
        created_by_user_id=current_user.id,
        expense_number=f"EXP-{date.today():%Y%m%d}-{uuid4().hex[:8].upper()}",
        expense_date=date.today(),
        amount=amount,
        tax_amount=money(to_decimal(data.get("tax_amount"), "0")),
        payment_method=(data.get("payment_method") or "cash"),
        vendor_name=(data.get("vendor_name") or "").strip(),
        description=(data.get("description") or "").strip(),
    )
    db.session.add(expense)
    db.session.flush()
    db.session.add(CashbookTransaction(
        shop_id=shop_id,
        transaction_key=f"expense-{expense.id}",
        transaction_date=expense.expense_date,
        transaction_type="expense",
        amount=amount + expense.tax_amount,
        payment_method=expense.payment_method,
        reference_number=expense.expense_number,
        description=expense.description,
        expense_id=expense.id,
        recorded_by_user_id=current_user.id,
    ))
    log_action(shop_id, current_user.id, "expense_created", "expense", expense.id, expense.expense_number)
    db.session.commit()
    return jsonify({"expense_id": expense.id, "expense_number": expense.expense_number}), 201


@expenses_bp.route("/<int:expense_id>/cancel", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def cancel_expense(expense_id: int):
    expense = get_shop_record_or_404(Expense, expense_id)
    if expense.status == "cancelled":
        return jsonify({"error": "Expense is already cancelled."}), 409
    expense.status = "cancelled"
    log_action(
        current_shop_id(),
        current_user.id,
        "expense_cancelled",
        "expense",
        expense.id,
        expense.expense_number,
    )
    db.session.commit()
    return jsonify({"message": "Expense cancelled."})


@expenses_bp.route("/cashbook", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def cashbook():
    shop_id = current_shop_id()
    data = request.get_json(silent=True) or {}
    amount = money(to_decimal(data.get("amount"), "0"))
    transaction_type = (data.get("transaction_type") or "").strip()
    if amount <= 0 or transaction_type not in ("income", "expense"):
        return jsonify({"error": "Valid transaction type and amount are required."}), 400
    row = CashbookTransaction(
        shop_id=shop_id,
        transaction_key=f"cashbook-{uuid4().hex}",
        transaction_date=date.today(),
        transaction_type=transaction_type,
        amount=amount,
        payment_method="cash",
        reference_number=(data.get("reference_number") or "").strip(),
        description=(data.get("description") or "").strip(),
        recorded_by_user_id=current_user.id,
    )
    db.session.add(row)
    db.session.flush()
    log_action(shop_id, current_user.id, "cashbook_transaction_created", "cashbook", row.id)
    db.session.commit()
    return jsonify({"transaction_id": row.id}), 201


@expenses_bp.route("/bank", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def bank_transaction():
    shop_id = current_shop_id()
    data = request.get_json(silent=True) or {}
    amount = money(to_decimal(data.get("amount"), "0"))
    transaction_type = (data.get("transaction_type") or "").strip()
    if amount <= 0 or transaction_type not in ("deposit", "withdrawal"):
        return jsonify({"error": "Valid transaction type and amount are required."}), 400
    row = BankTransaction(
        shop_id=shop_id,
        transaction_key=f"bank-{uuid4().hex}",
        transaction_date=date.today(),
        transaction_type=transaction_type,
        amount=amount,
        bank_name=(data.get("bank_name") or "").strip(),
        account_last4=(data.get("account_last4") or "").strip()[-4:],
        reference_number=(data.get("reference_number") or "").strip(),
        description=(data.get("description") or "").strip(),
        recorded_by_user_id=current_user.id,
    )
    db.session.add(row)
    db.session.flush()
    log_action(shop_id, current_user.id, "bank_transaction_created", "bank_transaction", row.id)
    db.session.commit()
    return jsonify({"transaction_id": row.id}), 201


@expenses_bp.route("/register", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def cash_register():
    shop_id = current_shop_id()
    data = request.get_json(silent=True) or {}
    register_date = date.today()
    row = CashRegister.query.filter_by(
        shop_id=shop_id, register_date=register_date
    ).first()
    if not row:
        row = CashRegister(
            shop_id=shop_id,
            register_date=register_date,
            created_by_user_id=current_user.id,
        )
        db.session.add(row)
    row.opening_cash = money(to_decimal(data.get("opening_cash"), "0"))
    row.closing_cash = money(to_decimal(data.get("closing_cash"), "0"))
    row.expected_cash = money(to_decimal(data.get("expected_cash"), "0"))
    row.difference = money(row.closing_cash - row.expected_cash)
    row.status = "closed" if data.get("status") == "closed" else "open"
    db.session.flush()
    log_action(shop_id, current_user.id, "cash_register_updated", "cash_register", row.id)
    db.session.commit()
    return jsonify({"register_id": row.id}), 201
