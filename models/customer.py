from extensions import db
from models.shop import utcnow


class Customer(db.Model):
    __tablename__ = "customers"
    __table_args__ = (
        db.Index("ix_customers_shop_name", "shop_id", "name"),
        db.Index("ix_customers_shop_phone", "shop_id", "phone"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name = db.Column(db.String(150), nullable=False)
    phone = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(150), nullable=False, default="")
    billing_address = db.Column(db.Text, nullable=False, default="")
    state = db.Column(db.String(80), nullable=False, default="")
    state_code = db.Column(db.String(4), nullable=False, default="")
    gstin = db.Column(db.String(20), nullable=False, default="")
    pan = db.Column(db.String(20), nullable=False, default="")
    financial_year = db.Column(db.String(9), nullable=False, default="2026-27", index=True)
    outstanding_balance = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    invoices = db.relationship("Invoice", backref="customer", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "phone": self.phone,
            "email": self.email,
            "billing_address": self.billing_address,
            "state": self.state,
            "state_code": self.state_code,
            "gstin": self.gstin,
            "pan": self.pan,
            "financial_year": self.financial_year,
            "outstanding_balance": float(self.outstanding_balance or 0),
        }
