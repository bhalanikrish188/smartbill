from decimal import Decimal

from extensions import db
from models.shop import utcnow


class CustomerLedger(db.Model):
    __tablename__ = "customer_ledgers"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "ledger_id", name="uq_customer_ledgers_shop_ledger_id"),
        db.UniqueConstraint("shop_id", "transaction_key", name="uq_customer_ledgers_shop_transaction_key"),
        db.Index("ix_customer_ledgers_shop_customer_date", "shop_id", "customer_id", "transaction_date"),
        db.Index("ix_customer_ledgers_shop_invoice", "shop_id", "invoice_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True, index=True)
    ledger_id = db.Column(db.String(40), nullable=False, index=True)
    transaction_key = db.Column(db.String(80), nullable=False)
    transaction_date = db.Column(db.Date, nullable=False, index=True)
    entry_type = db.Column(db.String(20), nullable=False)  # debit or credit
    description = db.Column(db.String(255), nullable=False)
    invoice_number = db.Column(db.String(40), nullable=False, default="")
    payment_method = db.Column(db.String(30), nullable=False, default="cash")
    reference_number = db.Column(db.String(80), nullable=False, default="")
    debit_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    credit_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    balance_after = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    customer = db.relationship("Customer", foreign_keys=[customer_id])
    invoice = db.relationship("Invoice", foreign_keys=[invoice_id])


class CustomerLedgerStatement(db.Model):
    __tablename__ = "customer_ledger_statements"

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id", ondelete="CASCADE"), nullable=False, index=True)
    statement_id = db.Column(db.String(40), nullable=False, unique=True)
    date_from = db.Column(db.Date, nullable=False)
    date_to = db.Column(db.Date, nullable=False)
    opening_balance = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    closing_balance = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    generated_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
