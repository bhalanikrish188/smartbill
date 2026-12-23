from extensions import db
from models.shop import utcnow


class Supplier(db.Model):
    __tablename__ = "suppliers"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "phone", name="uq_suppliers_shop_phone"),
        db.Index("ix_suppliers_shop_name", "shop_id", "name"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(150), nullable=False, default="")
    address = db.Column(db.Text, nullable=False, default="")
    gstin = db.Column(db.String(20), nullable=False, default="")
    pan = db.Column(db.String(20), nullable=False, default="")
    opening_balance = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    outstanding_balance = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="active", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class PurchaseInvoice(db.Model):
    __tablename__ = "purchase_invoices"
    __table_args__ = (
        db.UniqueConstraint(
            "shop_id", "purchase_number", name="uq_purchase_invoices_shop_number"
        ),
        db.Index("ix_purchase_invoices_shop_date", "shop_id", "purchase_date"),
        db.Index("ix_purchase_invoices_shop_status", "shop_id", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    supplier_id = db.Column(
        db.Integer, db.ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    purchase_number = db.Column(db.String(40), nullable=False)
    purchase_date = db.Column(db.Date, nullable=False)
    due_date = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="draft", index=True)
    subtotal = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    tax_total = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    grand_total = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    paid_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    balance_due = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    notes = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    items = db.relationship(
        "PurchaseItem",
        backref="purchase_invoice",
        cascade="all, delete-orphan",
        lazy="dynamic",
    )


class PurchaseItem(db.Model):
    __tablename__ = "purchase_items"
    __table_args__ = (
        db.Index("ix_purchase_items_shop_invoice", "shop_id", "purchase_invoice_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    purchase_invoice_id = db.Column(
        db.Integer,
        db.ForeignKey("purchase_invoices.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    product_name_snapshot = db.Column(db.String(160), nullable=False)
    sku_snapshot = db.Column(db.String(64), nullable=False, default="")
    quantity = db.Column(db.Numeric(12, 3), nullable=False)
    unit_price = db.Column(db.Numeric(12, 2), nullable=False)
    gst_rate = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    taxable_value = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    tax_total = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    line_total = db.Column(db.Numeric(12, 2), nullable=False, default=0)


class SupplierPayment(db.Model):
    __tablename__ = "supplier_payments"
    __table_args__ = (
        db.UniqueConstraint(
            "shop_id", "transaction_key", name="uq_supplier_payments_shop_key"
        ),
        db.Index("ix_supplier_payments_shop_supplier", "shop_id", "supplier_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    supplier_id = db.Column(
        db.Integer, db.ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    purchase_invoice_id = db.Column(
        db.Integer,
        db.ForeignKey("purchase_invoices.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )
    transaction_key = db.Column(db.String(80), nullable=False)
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    payment_method = db.Column(db.String(30), nullable=False, default="cash")
    reference_number = db.Column(db.String(80), nullable=False, default="")
    notes = db.Column(db.Text, nullable=False, default="")
    paid_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    recorded_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )


class SupplierLedger(db.Model):
    __tablename__ = "supplier_ledgers"
    __table_args__ = (
        db.UniqueConstraint(
            "shop_id", "transaction_key", name="uq_supplier_ledgers_shop_key"
        ),
        db.Index("ix_supplier_ledgers_shop_supplier", "shop_id", "supplier_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    supplier_id = db.Column(
        db.Integer, db.ForeignKey("suppliers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    purchase_invoice_id = db.Column(
        db.Integer,
        db.ForeignKey("purchase_invoices.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    transaction_key = db.Column(db.String(80), nullable=False)
    transaction_date = db.Column(db.Date, nullable=False, index=True)
    entry_type = db.Column(db.String(20), nullable=False)
    description = db.Column(db.String(255), nullable=False)
    debit_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    credit_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    balance_after = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    created_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
