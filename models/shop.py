from datetime import datetime, timezone
from extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Shop(db.Model):
    __tablename__ = "shops"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(160), nullable=False)
    owner_name = db.Column(db.String(120), nullable=False)
    business_type = db.Column(db.String(80), nullable=False, default="Retail Store")
    address = db.Column(db.Text, nullable=False, default="")
    state = db.Column(db.String(80), nullable=False, default="Maharashtra")
    state_code = db.Column(db.String(4), nullable=False, default="27")
    phone = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(150), nullable=False, index=True)
    gstin = db.Column(db.String(20), nullable=False, default="")
    pan = db.Column(db.String(20), nullable=False, default="")
    registration_number = db.Column(db.String(100), nullable=False, default="")
    logo_path = db.Column(db.String(255), nullable=False, default="")
    stamp_path = db.Column(db.String(255), nullable=False, default="")
    signature_path = db.Column(db.String(255), nullable=False, default="")
    is_active = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    settings = db.relationship(
        "ShopSettings", backref="shop", uselist=False, cascade="all, delete-orphan"
    )
    users = db.relationship("User", backref="shop", lazy="dynamic")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "owner_name": self.owner_name,
            "business_type": self.business_type,
            "address": self.address,
            "state": self.state,
            "state_code": self.state_code,
            "phone": self.phone,
            "email": self.email,
            "gstin": self.gstin,
            "pan": self.pan,
            "registration_number": self.registration_number,
            "logo_path": self.logo_path,
            "stamp_path": self.stamp_path,
            "signature_path": self.signature_path,
            "is_active": self.is_active,
        }


class ShopSettings(db.Model):
    __tablename__ = "shop_settings"

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    invoice_prefix = db.Column(db.String(20), nullable=False, default="INV")
    next_invoice_seq = db.Column(db.Integer, nullable=False, default=1)
    next_credit_note_seq = db.Column(db.Integer, nullable=False, default=1)
    default_template = db.Column(db.String(32), nullable=False, default="professional_gst")
    bank_name = db.Column(db.String(120), nullable=False, default="")
    account_holder_name = db.Column(db.String(120), nullable=False, default="")
    account_number = db.Column(db.String(60), nullable=False, default="")
    ifsc_code = db.Column(db.String(20), nullable=False, default="")
    account_type = db.Column(db.String(40), nullable=False, default="")
    branch_name = db.Column(db.String(120), nullable=False, default="")
    brand_color = db.Column(db.String(7), nullable=False, default="#1E7A45")
    invoice_heading = db.Column(db.String(40), nullable=False, default="INVOICE")
    payment_terms = db.Column(db.Text, nullable=False, default="")
    return_policy = db.Column(db.Text, nullable=False, default="")
    show_gstin = db.Column(db.Boolean, nullable=False, default=True)
    show_pan = db.Column(db.Boolean, nullable=False, default=True)
    show_bank_details = db.Column(db.Boolean, nullable=False, default=True)
    show_upi_qr = db.Column(db.Boolean, nullable=False, default=True)
    upi_id = db.Column(db.String(100), nullable=False, default="")
    invoice_footer = db.Column(
        db.Text, nullable=False, default="Thank you for your business! Visit again."
    )
    terms_conditions = db.Column(
        db.Text,
        nullable=False,
        default="1. Goods once sold will not be taken back without original bill.\n2. Subject to local jurisdiction.",
    )
    rounding_mode = db.Column(db.String(20), nullable=False, default="nearest")
    enable_igst_auto = db.Column(db.Boolean, nullable=False, default=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class ShopSyncState(db.Model):
    __tablename__ = "shop_sync_state"

    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), primary_key=True
    )
    revision = db.Column(db.Integer, nullable=False, default=0)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class BackupSnapshot(db.Model):
    __tablename__ = "backup_snapshots"

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    file_path = db.Column(db.String(255), nullable=False)
    revision = db.Column(db.Integer, nullable=False, default=0)
    size_bytes = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)


class IntegrationState(db.Model):
    __tablename__ = "integration_states"
    __table_args__ = (
        db.UniqueConstraint(
            "shop_id", "service_key", name="uq_integration_states_shop_key"
        ),
        db.Index("ix_integration_states_shop_status", "shop_id", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    service_key = db.Column(db.String(50), nullable=False)
    provider = db.Column(db.String(100), nullable=False)
    enabled = db.Column(db.Boolean, nullable=False, default=True)
    status = db.Column(db.String(30), nullable=False, default="not_configured")
    last_success_at = db.Column(db.DateTime, nullable=True)
    last_error = db.Column(db.Text, nullable=False, default="")
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(
        db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action = db.Column(db.String(80), nullable=False, index=True)
    entity_type = db.Column(db.String(50), nullable=False)
    entity_id = db.Column(db.Integer, nullable=True)
    details = db.Column(db.Text, nullable=False, default="")
    ip_address = db.Column(db.String(64), nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow, index=True)

    user = db.relationship("User", foreign_keys=[user_id])
