from datetime import date
from extensions import db
from models.shop import utcnow


class Invoice(db.Model):
    __tablename__ = "invoices"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "invoice_number", name="uq_invoices_shop_number"),
        db.Index("ix_invoices_shop_date", "shop_id", "invoice_date"),
        db.Index("ix_invoices_shop_status", "shop_id", "status", "payment_status"),
    )

    STATUS_DRAFT = "draft"
    STATUS_FINALIZED = "finalized"
    STATUS_CANCELLED = "cancelled"

    PAY_PAID = "paid"
    PAY_PARTIAL = "partially_paid"
    PAY_UNPAID = "unpaid"

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id = db.Column(
        db.Integer, db.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    created_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    invoice_number = db.Column(db.String(40), nullable=False)
    invoice_date = db.Column(db.Date, nullable=False, default=date.today)
    financial_year = db.Column(db.String(9), nullable=False, default="2026-27", index=True)
    due_date = db.Column(db.Date, nullable=True)

    # Lifecycle status: draft | finalized | cancelled
    status = db.Column(db.String(20), nullable=False, default=STATUS_FINALIZED)
    # Payment status: paid | partially_paid | unpaid
    payment_status = db.Column(db.String(20), nullable=False, default=PAY_UNPAID)

    template_name = db.Column(db.String(32), nullable=False, default="professional_gst")
    supply_type = db.Column(db.String(20), nullable=False, default="intra_state")

    bill_discount_type = db.Column(db.String(16), nullable=False, default="flat")  # flat | percent
    bill_discount_value = db.Column(db.Numeric(12, 2), nullable=False, default=0)

    subtotal = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    item_discount_total = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    bill_discount_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    taxable_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    cgst_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    sgst_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    igst_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    tax_total = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    round_off = db.Column(db.Numeric(8, 2), nullable=False, default=0)
    grand_total = db.Column(db.Numeric(12, 2), nullable=False, default=0)

    paid_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    balance_due = db.Column(db.Numeric(12, 2), nullable=False, default=0)

    coupon_offer_id = db.Column(db.Integer, db.ForeignKey("coupon_offers.id", ondelete="SET NULL"), nullable=True, index=True)
    coupon_code = db.Column(db.String(64), nullable=False, default="")
    coupon_name = db.Column(db.String(150), nullable=False, default="")
    coupon_discount = db.Column(db.Numeric(12, 2), nullable=False, default=0)

    previous_outstanding = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    current_invoice_outstanding = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    total_customer_outstanding = db.Column(db.Numeric(12, 2), nullable=False, default=0)

    payment_notes = db.Column(db.Text, nullable=False, default="")
    invoice_notes = db.Column(db.Text, nullable=False, default="")
    customer_name_override = db.Column(db.String(150), nullable=False, default="")
    hide_customer_name = db.Column(db.Boolean, nullable=False, default=False)

    # Cancellation / Credit Note workflow (preserves original invoice snapshots)
    cancelled_reason = db.Column(db.Text, nullable=False, default="")
    cancelled_at = db.Column(db.DateTime, nullable=True)
    cancelled_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    credit_note_number = db.Column(db.String(40), nullable=False, default="")
    pdf_path = db.Column(db.String(255), nullable=False, default="")

    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    shop = db.relationship("Shop", foreign_keys=[shop_id])
    created_by = db.relationship("User", foreign_keys=[created_by_user_id])
    cancelled_by = db.relationship("User", foreign_keys=[cancelled_by_user_id])
    items = db.relationship(
        "InvoiceItem", backref="invoice", cascade="all, delete-orphan", order_by="InvoiceItem.id"
    )
    payments = db.relationship(
        "Payment", backref="invoice", cascade="all, delete-orphan", order_by="Payment.paid_at"
    )

    @property
    def display_status(self) -> str:
        if self.status == self.STATUS_CANCELLED:
            return "cancelled"
        if self.status == self.STATUS_DRAFT:
            return "draft"
        return self.payment_status

    @property
    def display_customer_name(self) -> str:
        if self.hide_customer_name:
            return ""
        return self.customer_name_override or self.customer.name

    @property
    def is_locked(self) -> bool:
        return self.status in (self.STATUS_FINALIZED, self.STATUS_CANCELLED)


class InvoiceItem(db.Model):
    __tablename__ = "invoice_items"

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    invoice_id = db.Column(
        db.Integer, db.ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Immutable snapshots stored at billing time
    product_name_snapshot = db.Column(db.String(160), nullable=False)
    sku_snapshot = db.Column(db.String(64), nullable=False, default="")
    hsn_sac_snapshot = db.Column(db.String(32), nullable=False, default="")
    unit_snapshot = db.Column(db.String(24), nullable=False, default="PCS")

    quantity = db.Column(db.Numeric(12, 3), nullable=False, default=1)
    unit_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    discount_type = db.Column(db.String(16), nullable=False, default="flat")  # flat | percent
    discount_value = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    discount_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    taxable_value = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    gst_rate = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    cgst_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    sgst_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    igst_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    line_total = db.Column(db.Numeric(12, 2), nullable=False, default=0)

    product = db.relationship("Product", foreign_keys=[product_id])


class Payment(db.Model):
    __tablename__ = "payments"

    METHOD_CASH = "cash"
    METHOD_UPI = "upi"
    METHOD_CARD = "card"
    METHOD_BANK = "bank_transfer"
    METHOD_CREDIT = "credit"
    VALID_METHODS = (METHOD_CASH, METHOD_UPI, METHOD_CARD, METHOD_BANK, METHOD_CREDIT)

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    invoice_id = db.Column(
        db.Integer, db.ForeignKey("invoices.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_id = db.Column(
        db.Integer, db.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    recorded_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    payment_method = db.Column(db.String(24), nullable=False, default=METHOD_CASH)
    reference_number = db.Column(db.String(80), nullable=False, default="")
    notes = db.Column(db.Text, nullable=False, default="")
    paid_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    recorded_by = db.relationship("User", foreign_keys=[recorded_by_user_id])
