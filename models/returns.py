from decimal import Decimal

from extensions import db
from models.shop import utcnow


class ReturnExchange(db.Model):
    __tablename__ = "return_exchanges"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "return_id", name="uq_return_exchange_shop_return"),
        db.UniqueConstraint("shop_id", "exchange_id", name="uq_return_exchange_shop_exchange"),
        db.Index("ix_return_exchange_shop_type", "shop_id", "record_type"),
        db.Index("ix_return_exchange_shop_date", "shop_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    return_id = db.Column(db.String(40), nullable=False, index=True)
    exchange_id = db.Column(db.String(40), nullable=True, index=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True)
    record_type = db.Column(db.String(20), nullable=False, default="return")
    reason = db.Column(db.String(50), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="completed", index=True)
    returned_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    exchange_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    additional_payment = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    refund_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    refund_method = db.Column(db.String(30), nullable=False, default="cash")
    notes = db.Column(db.Text, nullable=False, default="")
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    items = db.relationship("ReturnExchangeItem", backref="record", lazy="dynamic", cascade="all, delete-orphan")
    invoice = db.relationship("Invoice", foreign_keys=[invoice_id])
    customer = db.relationship("Customer", foreign_keys=[customer_id])


class ReturnExchangeItem(db.Model):
    __tablename__ = "return_exchange_items"
    __table_args__ = (db.Index("ix_return_exchange_items_record", "record_id", "product_id"),)

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    record_id = db.Column(db.Integer, db.ForeignKey("return_exchanges.id", ondelete="CASCADE"), nullable=False, index=True)
    invoice_item_id = db.Column(db.Integer, db.ForeignKey("invoice_items.id", ondelete="RESTRICT"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True)
    quantity = db.Column(db.Numeric(12, 3), nullable=False, default=1)
    condition = db.Column(db.String(30), nullable=False, default="resalable")
    unit_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    returned_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    exchange_product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="RESTRICT"), nullable=True, index=True)
    exchange_quantity = db.Column(db.Numeric(12, 3), nullable=False, default=0)
    exchange_unit_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    exchange_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)

    invoice_item = db.relationship("InvoiceItem", foreign_keys=[invoice_item_id])
    product = db.relationship("Product", foreign_keys=[product_id])
    exchange_product = db.relationship("Product", foreign_keys=[exchange_product_id])
