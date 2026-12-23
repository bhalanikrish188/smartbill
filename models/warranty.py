from datetime import date

from extensions import db
from models.shop import utcnow


class Warranty(db.Model):
    __tablename__ = "warranties"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "warranty_id", name="uq_warranties_shop_warranty_id"),
        db.UniqueConstraint("shop_id", "serial_number", name="uq_warranties_shop_serial"),
        db.Index("ix_warranties_shop_status", "shop_id", "status"),
        db.Index("ix_warranties_shop_expiry", "shop_id", "warranty_expiry_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    warranty_id = db.Column(db.String(40), nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey("customers.id", ondelete="RESTRICT"), nullable=False, index=True)
    product_id = db.Column(db.Integer, db.ForeignKey("products.id", ondelete="RESTRICT"), nullable=False, index=True)
    invoice_id = db.Column(db.Integer, db.ForeignKey("invoices.id", ondelete="SET NULL"), nullable=True, index=True)
    customer_name = db.Column(db.String(150), nullable=False)
    mobile_number = db.Column(db.String(20), nullable=False)
    product_name = db.Column(db.String(160), nullable=False)
    serial_number = db.Column(db.String(100), nullable=False, index=True)
    invoice_number = db.Column(db.String(40), nullable=False, default="")
    purchase_date = db.Column(db.Date, nullable=False)
    warranty_start_date = db.Column(db.Date, nullable=False)
    warranty_expiry_date = db.Column(db.Date, nullable=False, index=True)
    status = db.Column(db.String(30), nullable=False, default="active", index=True)
    notes = db.Column(db.Text, nullable=False, default="")
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    renewals = db.relationship("WarrantyRenewal", backref="warranty", lazy="dynamic", cascade="all, delete-orphan")
    services = db.relationship("WarrantyService", backref="warranty", lazy="dynamic", cascade="all, delete-orphan")

    @property
    def remaining_days(self):
        if self.status == "under_service":
            return max(0, (self.warranty_expiry_date - date.today()).days)
        return max(0, (self.warranty_expiry_date - date.today()).days)

    @property
    def display_status(self):
        if self.status == "under_service":
            return "Under Service"
        days = (self.warranty_expiry_date - date.today()).days
        if days < 0:
            return "Expired"
        if days <= 30:
            return "Expiring Soon"
        return "Active"


class WarrantyRenewal(db.Model):
    __tablename__ = "warranty_renewals"
    __table_args__ = (db.Index("ix_warranty_renewals_shop_warranty", "shop_id", "warranty_id"),)

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    warranty_id = db.Column(db.Integer, db.ForeignKey("warranties.id", ondelete="CASCADE"), nullable=False, index=True)
    renewal_date = db.Column(db.Date, nullable=False)
    renewed_from = db.Column(db.Date, nullable=False)
    renewed_to = db.Column(db.Date, nullable=False)
    renewal_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    notes = db.Column(db.Text, nullable=False, default="")
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class WarrantyService(db.Model):
    __tablename__ = "warranty_services"
    __table_args__ = (db.Index("ix_warranty_services_shop_warranty", "shop_id", "warranty_id"),)

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    warranty_id = db.Column(db.Integer, db.ForeignKey("warranties.id", ondelete="CASCADE"), nullable=False, index=True)
    service_date = db.Column(db.Date, nullable=False)
    issue_description = db.Column(db.Text, nullable=False)
    action_taken = db.Column(db.Text, nullable=False, default="")
    service_status = db.Column(db.String(30), nullable=False, default="open")
    service_cost = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    notes = db.Column(db.Text, nullable=False, default="")
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
