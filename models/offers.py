from extensions import db
from models.shop import utcnow


class CouponOffer(db.Model):
    __tablename__ = "coupon_offers"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "coupon_code", name="uq_coupon_offers_shop_code"),
        db.UniqueConstraint("shop_id", "offer_id", name="uq_coupon_offers_shop_offer_id"),
        db.Index("ix_coupon_offers_shop_status", "shop_id", "is_active", "end_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    offer_id = db.Column(db.String(40), nullable=False, index=True)
    offer_name = db.Column(db.String(150), nullable=False)
    coupon_code = db.Column(db.String(64), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False, default="")
    offer_type = db.Column(db.String(40), nullable=False, default="flat")
    discount_type = db.Column(db.String(20), nullable=False, default="flat")
    discount_value = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    minimum_purchase = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    maximum_discount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    applicable_product_ids = db.Column(db.Text, nullable=False, default="")
    applicable_category_ids = db.Column(db.Text, nullable=False, default="")
    applicable_customer_ids = db.Column(db.Text, nullable=False, default="")
    minimum_quantity = db.Column(db.Numeric(12, 3), nullable=False, default=0)
    maximum_usage = db.Column(db.Integer, nullable=False, default=0)
    per_customer_usage = db.Column(db.Integer, nullable=False, default=0)
    buy_quantity = db.Column(db.Integer, nullable=False, default=0)
    get_quantity = db.Column(db.Integer, nullable=False, default=0)
    stackable = db.Column(db.Boolean, nullable=False, default=False)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class CouponUsage(db.Model):
    __tablename__ = "coupon_usages"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "usage_key", name="uq_coupon_usages_shop_usage_key"),
        db.Index("ix_coupon_usages_shop_offer", "shop_id", "offer_id"),
        db.Index("ix_coupon_usages_shop_customer", "shop_id", "customer_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    offer_id = db.Column(db.Integer, db.ForeignKey("coupon_offers.id", ondelete="RESTRICT"), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey("invoices.id", ondelete="RESTRICT"), nullable=False, index=True)
    usage_key = db.Column(db.String(80), nullable=False)
    coupon_code = db.Column(db.String(64), nullable=False)
    discount_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    original_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    final_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    used_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    offer = db.relationship("CouponOffer", foreign_keys=[offer_id])
    customer = db.relationship("Customer", foreign_keys=[customer_id])
    invoice = db.relationship("Invoice", foreign_keys=[invoice_id])
