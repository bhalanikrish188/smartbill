from decimal import Decimal

from extensions import db
from models.shop import utcnow


class StaffEmployee(db.Model):
    __tablename__ = "staff_employees"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "employee_id", name="uq_staff_employees_shop_employee_id"),
        db.Index("ix_staff_employees_shop_name", "shop_id", "name"),
        db.Index("ix_staff_employees_shop_status", "shop_id", "status"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id = db.Column(db.String(40), nullable=False, index=True)
    name = db.Column(db.String(150), nullable=False)
    mobile = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(150), nullable=False, default="")
    address = db.Column(db.Text, nullable=False, default="")
    joining_date = db.Column(db.Date, nullable=False)
    designation = db.Column(db.String(100), nullable=False)
    monthly_salary = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    profile_photo = db.Column(db.String(255), nullable=False, default="")
    status = db.Column(db.String(20), nullable=False, default="active", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)

    attendances = db.relationship("StaffAttendance", backref="employee", lazy="dynamic", cascade="all, delete-orphan")
    leave_requests = db.relationship("StaffLeaveRequest", backref="employee", lazy="dynamic", cascade="all, delete-orphan")
    salary_payments = db.relationship("StaffSalaryPayment", backref="employee", lazy="dynamic", cascade="all, delete-orphan")


class StaffAttendance(db.Model):
    __tablename__ = "staff_attendance"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "employee_id", "attendance_date", name="uq_staff_attendance_employee_date"),
        db.Index("ix_staff_attendance_shop_date", "shop_id", "attendance_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("staff_employees.id", ondelete="CASCADE"), nullable=False, index=True)
    attendance_date = db.Column(db.Date, nullable=False, index=True)
    status = db.Column(db.String(20), nullable=False, default="present")
    check_in = db.Column(db.Time, nullable=True)
    check_out = db.Column(db.Time, nullable=True)
    working_hours = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    notes = db.Column(db.Text, nullable=False, default="")
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)


class StaffHoliday(db.Model):
    __tablename__ = "staff_holidays"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "holiday_date", name="uq_staff_holidays_shop_date"),
        db.Index("ix_staff_holidays_shop_date", "shop_id", "holiday_date"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    holiday_date = db.Column(db.Date, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    is_optional = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class StaffLeaveRequest(db.Model):
    __tablename__ = "staff_leave_requests"
    __table_args__ = (db.Index("ix_staff_leave_shop_dates", "shop_id", "start_date", "end_date"),)

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("staff_employees.id", ondelete="CASCADE"), nullable=False, index=True)
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    leave_type = db.Column(db.String(30), nullable=False, default="casual")
    reason = db.Column(db.Text, nullable=False, default="")
    status = db.Column(db.String(20), nullable=False, default="pending", index=True)
    reviewed_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)


class StaffSalaryPayment(db.Model):
    __tablename__ = "staff_salary_payments"
    __table_args__ = (
        db.UniqueConstraint("shop_id", "employee_id", "salary_year", "salary_month", name="uq_staff_salary_period"),
        db.Index("ix_staff_salary_shop_period", "shop_id", "salary_year", "salary_month"),
    )

    id = db.Column(db.Integer, primary_key=True)
    shop_id = db.Column(db.Integer, db.ForeignKey("shops.id", ondelete="CASCADE"), nullable=False, index=True)
    employee_id = db.Column(db.Integer, db.ForeignKey("staff_employees.id", ondelete="CASCADE"), nullable=False, index=True)
    salary_year = db.Column(db.Integer, nullable=False)
    salary_month = db.Column(db.Integer, nullable=False)
    present_days = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    absent_days = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    half_days = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    leave_days = db.Column(db.Numeric(5, 2), nullable=False, default=0)
    gross_salary = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    deductions = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    additions = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    net_salary = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    paid_amount = db.Column(db.Numeric(12, 2), nullable=False, default=0)
    payment_method = db.Column(db.String(30), nullable=False, default="cash")
    payment_date = db.Column(db.Date, nullable=True)
    status = db.Column(db.String(20), nullable=False, default="calculated")
    created_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
