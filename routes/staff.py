import csv
import io
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

from flask import Blueprint, Response, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from extensions import db
from models.staff import StaffEmployee, StaffAttendance, StaffHoliday, StaffLeaveRequest, StaffSalaryPayment
from models.user import User
from services.audit_service import log_action
from services.tenant import current_shop_id, get_shop_record_or_404, role_required, save_shop_upload

staff_bp = Blueprint("staff", __name__)


def parse_date(value, fallback=None):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return fallback


def parse_time(value):
    try:
        return datetime.strptime(value, "%H:%M").time()
    except (TypeError, ValueError):
        return None


def money(value):
    try:
        return Decimal(str(value or 0)).quantize(Decimal("0.01"))
    except Exception:
        return Decimal("0.00")


def new_employee_id():
    return f"EMP-{date.today():%Y%m%d}-{uuid.uuid4().hex[:6].upper()}"


def calculate_working_hours(check_in, check_out):
    if not check_in or not check_out:
        return Decimal("0")
    start = datetime.combine(date.today(), check_in)
    end = datetime.combine(date.today(), check_out)
    if end < start:
        return Decimal("0")
    return (Decimal(str((end - start).total_seconds())) / Decimal("3600")).quantize(Decimal("0.01"))


@staff_bp.route("/staff")
@login_required
def dashboard():
    shop_id = current_shop_id()
    today = date.today()
    employees = StaffEmployee.query.filter_by(shop_id=shop_id, status="active").all()
    today_rows = StaffAttendance.query.filter_by(shop_id=shop_id, attendance_date=today).all()
    present = sum(1 for row in today_rows if row.status == "present")
    absent = sum(1 for row in today_rows if row.status == "absent")
    pending_leaves = StaffLeaveRequest.query.filter_by(shop_id=shop_id, status="pending").count()
    return render_template("staff/dashboard.html", stats={"employees": len(employees), "present": present, "absent": absent, "pending_leaves": pending_leaves}, recent=today_rows)


@staff_bp.route("/staff/employees")
@login_required
def index():
    shop_id = current_shop_id()
    q = (request.args.get("q") or "").strip()
    status = (request.args.get("status") or "all").strip()
    query = StaffEmployee.query.filter_by(shop_id=shop_id)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(StaffEmployee.name.ilike(like), StaffEmployee.mobile.ilike(like), StaffEmployee.employee_id.ilike(like), StaffEmployee.designation.ilike(like)))
    if status in ("active", "inactive"):
        query = query.filter_by(status=status)
    employees = query.order_by(StaffEmployee.name.asc()).paginate(page=max(1, request.args.get("page", 1, type=int)), per_page=15, error_out=False)
    return render_template("staff/index.html", employees=employees, q=q, status=status)


@staff_bp.route("/staff/employees/add")
@login_required
def add():
    return render_template("staff/form.html", employee=None, today=date.today())


@staff_bp.route("/staff/employees/save", methods=["POST"])
@login_required
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def save_employee():
    shop_id = current_shop_id()
    employee_id = request.form.get("employee_record_id", type=int)
    name = (request.form.get("name") or "").strip()
    mobile = (request.form.get("mobile") or "").strip()
    designation = (request.form.get("designation") or "").strip()
    if not name or not mobile or not designation:
        flash("Name, mobile, and designation are required.", "danger")
        return redirect(url_for("staff.add"))

    if employee_id:
        employee = get_shop_record_or_404(StaffEmployee, employee_id)
        action = "staff_employee_updated"
    else:
        employee = StaffEmployee(shop_id=shop_id, employee_id=new_employee_id())
        db.session.add(employee)
        action = "staff_employee_created"

    try:
        if request.files.get("profile_photo"):
            employee.profile_photo = save_shop_upload(request.files["profile_photo"], shop_id, "staff")
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("staff.edit", employee_id=employee_id) if employee_id else url_for("staff.add"))

    employee.name = name
    employee.mobile = mobile
    employee.email = (request.form.get("email") or "").strip()
    employee.address = (request.form.get("address") or "").strip()
    employee.joining_date = parse_date(request.form.get("joining_date"), date.today())
    employee.designation = designation
    employee.monthly_salary = money(request.form.get("monthly_salary"))
    employee.status = "inactive" if request.form.get("status") == "inactive" else "active"
    db.session.flush()
    log_action(shop_id, current_user.id, action, "staff_employee", employee.id, employee.employee_id)
    db.session.commit()
    flash("Employee saved successfully.", "success")
    return redirect(url_for("staff.detail", employee_id=employee.id))


@staff_bp.route("/staff/employees/<int:employee_id>")
@login_required
def detail(employee_id: int):
    employee = get_shop_record_or_404(StaffEmployee, employee_id)
    attendances = employee.attendances.order_by(StaffAttendance.attendance_date.desc()).limit(31).all()
    leaves = employee.leave_requests.order_by(StaffLeaveRequest.created_at.desc()).limit(20).all()
    salaries = employee.salary_payments.order_by(StaffSalaryPayment.salary_year.desc(), StaffSalaryPayment.salary_month.desc()).limit(12).all()
    return render_template("staff/detail.html", employee=employee, attendances=attendances, leaves=leaves, salaries=salaries)


@staff_bp.route("/staff/employees/<int:employee_id>/edit")
@login_required
def edit(employee_id: int):
    employee = get_shop_record_or_404(StaffEmployee, employee_id)
    return render_template("staff/form.html", employee=employee, today=date.today())


@staff_bp.route("/staff/employees/<int:employee_id>/delete", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def delete_employee(employee_id: int):
    employee = get_shop_record_or_404(StaffEmployee, employee_id)
    has_history = (
        StaffAttendance.query.filter_by(shop_id=current_shop_id(), employee_id=employee.id).first()
        or StaffLeaveRequest.query.filter_by(shop_id=current_shop_id(), employee_id=employee.id).first()
        or StaffSalaryPayment.query.filter_by(shop_id=current_shop_id(), employee_id=employee.id).first()
    )
    if has_history:
        employee.status = "inactive"
        action = "staff_employee_archived"
        message = "Employee archived because attendance or salary history exists."
    else:
        db.session.delete(employee)
        action = "staff_employee_deleted"
        message = "Employee deleted."
    log_action(current_shop_id(), current_user.id, action, "staff_employee", employee_id, employee.employee_id)
    db.session.commit()
    flash(message, "success")
    return redirect(url_for("staff.index"))


@staff_bp.route("/staff/attendance")
@login_required
def attendance():
    shop_id = current_shop_id()
    selected_date = parse_date(request.args.get("date"), date.today())
    employees = StaffEmployee.query.filter_by(shop_id=shop_id, status="active").order_by(StaffEmployee.name.asc()).all()
    rows = {row.employee_id: row for row in StaffAttendance.query.filter_by(shop_id=shop_id, attendance_date=selected_date).all()}
    month = parse_date(request.args.get("month"), date.today().replace(day=1))
    year, month_num = month.year, month.month
    month_rows = StaffAttendance.query.filter(StaffAttendance.shop_id == shop_id, db.extract("year", StaffAttendance.attendance_date) == year, db.extract("month", StaffAttendance.attendance_date) == month_num).all()
    return render_template("staff/attendance.html", employees=employees, selected_date=selected_date, month=month, rows=rows, month_rows=month_rows)


@staff_bp.route("/staff/attendance/save", methods=["POST"])
@login_required
def save_attendance():
    shop_id = current_shop_id()
    selected_date = parse_date(request.form.get("attendance_date"), date.today())
    for employee in StaffEmployee.query.filter_by(shop_id=shop_id).all():
        status = request.form.get(f"status_{employee.id}")
        if status not in ("present", "absent", "half_day", "leave"):
            continue
        row = StaffAttendance.query.filter_by(shop_id=shop_id, employee_id=employee.id, attendance_date=selected_date).first()
        if not row:
            row = StaffAttendance(shop_id=shop_id, employee_id=employee.id, attendance_date=selected_date)
            db.session.add(row)
        row.status = status
        row.check_in = parse_time(request.form.get(f"check_in_{employee.id}"))
        row.check_out = parse_time(request.form.get(f"check_out_{employee.id}"))
        row.working_hours = calculate_working_hours(row.check_in, row.check_out) if status in ("present", "half_day") else Decimal("0")
        row.notes = (request.form.get(f"notes_{employee.id}") or "").strip()
        row.created_by_user_id = current_user.id
    db.session.flush()
    log_action(shop_id, current_user.id, "attendance_marked", "attendance", None, selected_date.isoformat())
    db.session.commit()
    flash("Attendance saved successfully.", "success")
    return redirect(url_for("staff.attendance", date=selected_date.isoformat()))


@staff_bp.route("/staff/leaves")
@login_required
def leaves():
    shop_id = current_shop_id()
    employees = StaffEmployee.query.filter_by(shop_id=shop_id, status="active").order_by(StaffEmployee.name.asc()).all()
    status = (request.args.get("status") or "all").strip()
    query = StaffLeaveRequest.query.filter_by(shop_id=shop_id)
    if status in ("pending", "approved", "rejected"):
        query = query.filter_by(status=status)
    requests = query.order_by(StaffLeaveRequest.created_at.desc()).paginate(page=max(1, request.args.get("page", 1, type=int)), per_page=15, error_out=False)
    return render_template("staff/leaves.html", employees=employees, requests=requests, status=status)


@staff_bp.route("/staff/leaves/save", methods=["POST"])
@login_required
def save_leave():
    shop_id = current_shop_id()
    employee = get_shop_record_or_404(StaffEmployee, request.form.get("employee_id", type=int))
    start = parse_date(request.form.get("start_date"))
    end = parse_date(request.form.get("end_date"))
    if not start or not end or end < start:
        flash("Valid leave start and end dates are required.", "danger")
        return redirect(url_for("staff.leaves"))
    leave = StaffLeaveRequest(shop_id=shop_id, employee_id=employee.id, start_date=start, end_date=end, leave_type=(request.form.get("leave_type") or "casual"), reason=(request.form.get("reason") or "").strip())
    db.session.add(leave)
    db.session.flush()
    log_action(shop_id, current_user.id, "leave_requested", "staff_leave", leave.id, employee.employee_id)
    db.session.commit()
    flash("Leave request submitted.", "success")
    return redirect(url_for("staff.leaves"))


@staff_bp.route("/staff/leaves/<int:leave_id>/<string:action>", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def review_leave(leave_id: int, action: str):
    leave = get_shop_record_or_404(StaffLeaveRequest, leave_id)
    if action not in ("approve", "reject"):
        flash("Invalid leave action.", "danger")
        return redirect(url_for("staff.leaves"))
    leave.status = "approved" if action == "approve" else "rejected"
    leave.reviewed_by_user_id = current_user.id
    db.session.flush()
    log_action(current_shop_id(), current_user.id, f"leave_{leave.status}", "staff_leave", leave.id)
    db.session.commit()
    flash("Leave request updated.", "success")
    return redirect(url_for("staff.leaves"))


@staff_bp.route("/staff/holidays", methods=["GET", "POST"])
@login_required
def holidays():
    shop_id = current_shop_id()
    if request.method == "POST":
        holiday_date = parse_date(request.form.get("holiday_date"))
        name = (request.form.get("name") or "").strip()
        if not holiday_date or not name:
            flash("Holiday date and name are required.", "danger")
        elif StaffHoliday.query.filter_by(shop_id=shop_id, holiday_date=holiday_date).first():
            flash("A holiday already exists on this date.", "danger")
        else:
            holiday = StaffHoliday(shop_id=shop_id, holiday_date=holiday_date, name=name, is_optional=request.form.get("is_optional") == "on")
            db.session.add(holiday)
            db.session.flush()
            log_action(shop_id, current_user.id, "holiday_created", "staff_holiday", holiday.id, name)
            db.session.commit()
            flash("Holiday added.", "success")
        return redirect(url_for("staff.holidays"))
    rows = StaffHoliday.query.filter_by(shop_id=shop_id).order_by(StaffHoliday.holiday_date.asc()).all()
    return render_template("staff/holidays.html", holidays=rows)


@staff_bp.route("/staff/salary")
@login_required
def salary():
    shop_id = current_shop_id()
    month = parse_date(request.args.get("month"), date.today().replace(day=1))
    employees = StaffEmployee.query.filter_by(shop_id=shop_id, status="active").order_by(StaffEmployee.name.asc()).all()
    records = StaffSalaryPayment.query.filter_by(shop_id=shop_id, salary_year=month.year, salary_month=month.month).all()
    record_map = {row.employee_id: row for row in records}
    return render_template("staff/salary.html", employees=employees, month=month, records=record_map)


@staff_bp.route("/staff/salary/save", methods=["POST"])
@login_required
def save_salary():
    shop_id = current_shop_id()
    month = parse_date(request.form.get("month"), date.today().replace(day=1))
    employee = get_shop_record_or_404(StaffEmployee, request.form.get("employee_id", type=int))
    present = Decimal(str(request.form.get("present_days") or 0))
    absent = Decimal(str(request.form.get("absent_days") or 0))
    half = Decimal(str(request.form.get("half_days") or 0))
    leave = Decimal(str(request.form.get("leave_days") or 0))
    additions = money(request.form.get("additions"))
    deductions = money(request.form.get("deductions"))

    calendar_days = (month.replace(month=month.month % 12 + 1, day=1) - timedelta(days=1)).day if month.month != 12 else 31
    working_units = present + (half * Decimal("0.5")) + leave
    if calendar_days:
        gross = money(employee.monthly_salary * working_units / Decimal(str(calendar_days)))
    else:
        gross = employee.monthly_salary
    net = gross + additions - deductions

    record = StaffSalaryPayment.query.filter_by(shop_id=shop_id, employee_id=employee.id, salary_year=month.year, salary_month=month.month).first()
    if not record:
        record = StaffSalaryPayment(shop_id=shop_id, employee_id=employee.id, salary_year=month.year, salary_month=month.month)
        db.session.add(record)
    record.present_days = present
    record.absent_days = absent
    record.half_days = half
    record.leave_days = leave
    record.gross_salary = gross
    record.deductions = deductions
    record.additions = additions
    record.net_salary = net
    record.status = "calculated"
    record.created_by_user_id = current_user.id
    db.session.flush()
    log_action(shop_id, current_user.id, "salary_calculated", "staff_salary", record.id, employee.employee_id)
    db.session.commit()
    flash("Salary calculated successfully.", "success")
    return redirect(url_for("staff.salary", month=month.isoformat()))


@staff_bp.route("/staff/salary/pay", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def pay_salary():
    record = get_shop_record_or_404(StaffSalaryPayment, request.form.get("salary_id", type=int))
    paid = money(request.form.get("paid_amount"))
    record.paid_amount = min(paid, money(record.net_salary))
    record.payment_method = (request.form.get("payment_method") or "cash")
    record.payment_date = parse_date(request.form.get("payment_date"), date.today())
    record.status = "paid" if record.paid_amount >= record.net_salary else "partial"
    db.session.flush()
    log_action(current_shop_id(), current_user.id, "salary_paid", "staff_salary", record.id, str(record.paid_amount))
    db.session.commit()
    flash("Salary payment recorded.", "success")
    return redirect(url_for("staff.salary", month=date(record.salary_year, record.salary_month, 1).isoformat()))


@staff_bp.route("/staff/export/csv")
@login_required
def export_attendance_csv():
    shop_id = current_shop_id()
    month = parse_date(request.args.get("month"), date.today().replace(day=1))
    rows = StaffAttendance.query.filter(StaffAttendance.shop_id == shop_id, db.extract("year", StaffAttendance.attendance_date) == month.year, db.extract("month", StaffAttendance.attendance_date) == month.month).order_by(StaffAttendance.attendance_date.asc()).all()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Employee ID", "Employee", "Date", "Status", "Check In", "Check Out", "Working Hours"])
    for row in rows:
        writer.writerow([row.employee.employee_id, row.employee.name, row.attendance_date, row.status, row.check_in or "", row.check_out or "", row.working_hours])
    return Response(output.getvalue(), mimetype="text/csv", headers={"Content-Disposition": f"attachment; filename=attendance-{month:%Y-%m}.csv"})


@staff_bp.route("/staff/export/pdf")
@login_required
def export_attendance_pdf():
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.pdfgen import canvas
    shop_id = current_shop_id()
    month = parse_date(request.args.get("month"), date.today().replace(day=1))
    rows = StaffAttendance.query.filter(StaffAttendance.shop_id == shop_id, db.extract("year", StaffAttendance.attendance_date) == month.year, db.extract("month", StaffAttendance.attendance_date) == month.month).order_by(StaffAttendance.attendance_date.asc()).all()
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=landscape(A4))
    w, h = landscape(A4)
    pdf.setFont("Helvetica-Bold", 16)
    pdf.drawCentredString(w / 2, h - 50, f"Monthly Attendance Report - {month.strftime('%B %Y')}")
    y = h - 90
    pdf.setFont("Helvetica-Bold", 9)
    for x, title in [(40, "Employee"), (220, "Date"), (300, "Status"), (390, "Check In"), (470, "Check Out"), (550, "Hours")]:
        pdf.drawString(x, y, title)
    y -= 18
    pdf.setFont("Helvetica", 8)
    for row in rows:
        if y < 40:
            pdf.showPage()
            y = h - 50
        pdf.drawString(40, y, row.employee.name[:30])
        pdf.drawString(220, y, row.attendance_date.strftime("%d-%m-%Y"))
        pdf.drawString(300, y, row.status.replace("_", " ").title())
        pdf.drawString(390, y, str(row.check_in or ""))
        pdf.drawString(470, y, str(row.check_out or ""))
        pdf.drawString(550, y, str(row.working_hours))
        y -= 16
    pdf.save()
    output.seek(0)
    return send_file(output, mimetype="application/pdf", as_attachment=True, download_name=f"attendance-{month:%Y-%m}.pdf")
