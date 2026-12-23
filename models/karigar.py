from decimal import Decimal

from extensions import db
from models.shop import utcnow


class Karigar(db.Model):
    __tablename__ = "karigars"
    __table_args__ = (
        db.Index("ix_karigars_shop_name", "shop_id", "name"),
        db.Index("ix_karigars_shop_status", "shop_id", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    mobile = db.Column(db.String(20), nullable=False)
    address = db.Column(db.Text, nullable=False, default="")
    joining_date = db.Column(db.Date, nullable=False)
    work_type = db.Column(db.String(100), nullable=False, default="")
    salary_type = db.Column(db.String(20), nullable=False, default="monthly")
    daily_salary = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    monthly_salary = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    opening_balance = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    notes = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(20), nullable=False, default="active", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    transactions = db.relationship("KarigarTransaction", backref="karigar", lazy="dynamic", cascade="all, delete-orphan")
    salaries = db.relationship("KarigarSalary", backref="karigar", lazy="dynamic", cascade="all, delete-orphan")

    @property
    def current_balance(self):
        debit = db.session.query(db.func.coalesce(db.func.sum(KarigarTransaction.debit_amount), 0)).filter(
            KarigarTransaction.karigar_id == self.id
        ).scalar()
        credit = db.session.query(db.func.coalesce(db.func.sum(KarigarTransaction.credit_amount), 0)).filter(
            KarigarTransaction.karigar_id == self.id
        ).scalar()
        return Decimal(str(debit or 0)) - Decimal(str(credit or 0))

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "mobile": self.mobile,
            "address": self.address,
            "joining_date": self.joining_date.isoformat() if self.joining_date else "",
            "work_type": self.work_type,
            "salary_type": self.salary_type,
            "daily_salary": float(self.daily_salary or 0),
            "monthly_salary": float(self.monthly_salary or 0),
            "opening_balance": float(self.opening_balance or 0),
            "notes": self.notes,
            "status": self.status,
        }


class KarigarTransaction(db.Model):
    __tablename__ = "karigar_transactions"
    __table_args__ = (
        db.Index("ix_karigar_tx_shop_karigar", "shop_id", "karigar_id"),
        db.Index("ix_karigar_tx_shop_date", "shop_id", "transaction_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    karigar_id = db.Column(db.Integer, db.ForeignKey("karigars.id", ondelete="RESTRICT"), nullable=False, index=True)
    salary_id = db.Column(db.Integer, db.ForeignKey("karigar_salaries.id", ondelete="SET NULL"), nullable=True, index=True)
    transaction_type = db.Column(db.String(30), nullable=False, index=True)
    transaction_date = db.Column(db.Date, nullable=False, index=True)
    debit_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    credit_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    payment_method = db.Column(db.String(30), nullable=False, default="cash")
    reference_number = db.Column(db.String(100), nullable=False, default="")
    description = db.Column(db.Text, nullable=False, default="")
    receipt_path = db.Column(db.String(255), nullable=False, default="")
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class KarigarSalary(db.Model):
    __tablename__ = "karigar_salaries"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "karigar_id", "salary_year", "salary_month", name="uq_karigar_salary_period"),
        db.Index("ix_karigar_salary_shop_period", "shop_id", "salary_year", "salary_month"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    karigar_id = db.Column(db.Integer, db.ForeignKey("karigars.id", ondelete="RESTRICT"), nullable=False, index=True)
    salary_type = db.Column(db.String(20), nullable=False, default="monthly")
    salary_month = db.Column(db.Integer, nullable=False)
    salary_year = db.Column(db.Integer, nullable=False)
    working_days = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    daily_rate = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    extra_work_payment = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    bonus = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    deduction = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    advance_adjustment = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    final_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    paid_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default="pending")
    notes = db.Column(db.Text, nullable=False, default="")
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    @property
    def remaining_amount(self):
        return max(Decimal("0"), Decimal(str(self.final_amount or 0)) - Decimal(str(self.paid_amount or 0)))
