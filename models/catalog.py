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
