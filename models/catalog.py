from extensions import db
from models.shop import utcnow


class Category(db.Model):
    __tablename__ = "categories"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "name", name="uq_categories_shop_name"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(255), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    products = db.relationship("Product", backref="category", lazy="dynamic")


class Product(db.Model):
    __tablename__ = "products"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "sku", name="uq_products_shop_sku"),
        db.Index("ix_products_shop_name", "shop_id", "name"),
        db.Index("ix_products_shop_barcode", "shop_id", "barcode"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name = db.Column(db.String(160), nullable=False)
    sku = db.Column(db.String(64), nullable=False)
    hsn_sac = db.Column(db.String(32), nullable=False, default="")
    barcode = db.Column(db.String(64), nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")
    purchase_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    selling_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    gst_rate = db.Column(db.Numeric(5, 2), nullable=False, default=18)
    stock_qty = db.Column(db.Numeric(12, 3), nullable=False, default=0)
    unit = db.Column(db.String(24), nullable=False, default="PCS")
    low_stock_threshold = db.Column(db.Numeric(12, 3), nullable=False, default=5)
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "sku": self.sku,
            "hsn_sac": self.hsn_sac,
            "barcode": self.barcode,
            "category_id": self.category_id,
            "category_name": self.category.name if self.category else "Uncategorized",
            "description": self.description,
            "purchase_price": float(self.purchase_price or 0),
            "selling_price": float(self.selling_price or 0),
            "gst_rate": float(self.gst_rate or 0),
            "stock_qty": float(self.stock_qty or 0),
            "unit": self.unit,
            "is_active": self.is_active,
        }


class StockTransaction(db.Model):
    __tablename__ = "stock_transactions"
    __table_args__ = (
        db.UniqueConstraint(
            "shop_id",
            "transaction_key",
            name="uq_stock_transactions_shop_key",
        ),
        db.Index("ix_stock_transactions_shop_product", "shop_id", "product_id"),
        db.Index("ix_stock_transactions_shop_date", "shop_id", "created_at"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    transaction_key = db.Column(db.String(80), nullable=False)
    transaction_type = db.Column(db.String(30), nullable=False)
    quantity = db.Column(db.Numeric(12, 3), nullable=False)
    previous_quantity = db.Column(db.Numeric(12, 3), nullable=False)
    new_quantity = db.Column(db.Numeric(12, 3), nullable=False)
    reference_type = db.Column(db.String(40), nullable=False, default="")
    reference_id = db.Column(db.Integer, nullable=True)
    notes = db.Column(db.Text, nullable=False, default="")
    created_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    product = db.relationship("Product", foreign_keys=[product_id])


class ProductPriceHistory(db.Model):
    __tablename__ = "product_price_history"
    __table_args__ = (
        db.Index("ix_product_price_history_shop_product", "shop_id", "product_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    old_purchase_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    old_selling_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    new_purchase_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    new_selling_price = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    changed_by_user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class ProductExpiryRecord(db.Model):
    __tablename__ = "product_expiry_records"
    __table_args__ = (
        db.Index("ix_product_expiry_shop_date", "shop_id", "expiry_date"),
        db.Index("ix_product_expiry_shop_product", "shop_id", "product_id"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    batch_number = db.Column(db.String(80), nullable=False, default="")
    expiry_date = db.Column(db.Date, nullable=False, index=True)
    quantity = db.Column(db.Numeric(12, 3), nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="active", index=True)
    notes = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)

    product = db.relationship("Product", foreign_keys=[product_id])
