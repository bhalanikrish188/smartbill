from extensions import db
from models.shop import utcnow


class ExpenseCategory(db.Model):
    __tablename__ = "expense_categories"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "name", name="uq_expense_categories_shop_name"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(255), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class Expense(db.Model):
    __tablename__ = "expenses"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "expense_number", name="uq_expenses_shop_number"),
        db.Index("ix_expenses_shop_date", "shop_id", "expense_date"),
        db.Index("ix_expenses_shop_status", "shop_id", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id = db.Column(
        db.Integer,
        db.ForeignKey("expense_categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    expense_number = db.Column(db.String(40), nullable=False)
    expense_date = db.Column(db.Date, nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    tax_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    payment_method = db.Column(db.String(30), nullable=False, default="cash")
    vendor_name = db.Column(db.String(150), nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(20), nullable=False, default="recorded", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class CashRegister(db.Model):
    __tablename__ = "cash_registers"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "register_date", name="uq_cash_registers_shop_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    register_date = db.Column(db.Date, nullable=False, index=True)
    opening_cash = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    closing_cash = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    expected_cash = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    difference = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="open")
    created_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class CashbookTransaction(db.Model):
    __tablename__ = "cashbook_transactions"
    __table_args__ = (
        db.UniqueConstraint(
            "shop_id", "transaction_key", name="uq_cashbook_transactions_shop_key"
        ),
        db.Index("ix_cashbook_shop_date", "shop_id", "transaction_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transaction_key = db.Column(db.String(80), nullable=False)
    transaction_date = db.Column(db.Date, nullable=False, index=True)
    transaction_type = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    payment_method = db.Column(db.String(30), nullable=False, default="cash")
    reference_number = db.Column(db.String(80), nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")
    invoice_id = db.Column(
        db.Integer, db.ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True
    )
    purchase_invoice_id = db.Column(
        db.Integer,
        db.ForeignKey("purchase_invoices.id", ondelete="SET NULL"),
        nullable=True,
    )
    expense_id = db.Column(
        db.Integer, db.ForeignKey("expenses.id", ondelete="SET NULL"), nullable=True
    )
    recorded_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class BankTransaction(db.Model):
    __tablename__ = "bank_transactions"
    __table_args__ = (
        db.UniqueConstraint(
            "shop_id", "transaction_key", name="uq_bank_transactions_shop_key"
        ),
        db.Index("ix_bank_transactions_shop_date", "shop_id", "transaction_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    transaction_key = db.Column(db.String(80), nullable=False)
    transaction_date = db.Column(db.Date, nullable=False, index=True)
    transaction_type = db.Column(db.String(20), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    bank_name = db.Column(db.String(120), nullable=False, default="")
    account_last4 = db.Column(db.String(4), nullable=False, default="")
    reference_number = db.Column(db.String(80), nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")
    recorded_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
