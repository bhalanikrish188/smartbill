from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, send_from_directory, url_for
from flask_login import current_user, login_required
from sqlalchemy import func, or_
from werkzeug.utils import secure_filename

from extensions import db
from models.karigar import Karigar, KarigarSalary, KarigarTransaction
from models.user import User
from services.audit_service import log_action
from services.tenant import current_shop_id, get_shop_record_or_404, role_required


karigar_bp = Blueprint("karigar", __name__)


def money(value, default="0"):
    try:
        return Decimal(str(value or default)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return Decimal(default).quantize(Decimal("0.01"))


def parse_date(value, fallback=None):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return fallback or date.today()


def save_receipt(file_storage, shop_id):
    if not file_storage or not file_storage.filename:
        return ""
    filename = secure_filename(file_storage.filename)
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if ext not in {"jpg", "jpeg", "png", "pdf", "webp"}:
        raise ValueError("Receipt must be JPG, PNG, WEBP, or PDF.")
    shop_dir = Path(current_app.config["UPLOAD_FOLDER"]) / f"shop_{shop_id}" / "receipts"
    shop_dir.mkdir(parents=True, exist_ok=True)
    unique_name = f"receipt_{uuid4().hex[:12]}.{ext}"
    file_storage.save(str(shop_dir / unique_name))
    return f"shop_{shop_id}/receipts/{unique_name}"


def karigar_balance(karigar):
    debit = db.session.query(func.coalesce(func.sum(KarigarTransaction.debit_amount), 0)).filter(
        KarigarTransaction.karigar_id == karigar.id
    ).scalar()
    credit = db.session.query(func.coalesce(func.sum(KarigarTransaction.credit_amount), 0)).filter(
        KarigarTransaction.karigar_id == karigar.id
    ).scalar()
    return money(debit) - money(credit)


def ledger_rows(shop_id, karigar):
    rows = KarigarTransaction.query.filter_by(shop_id=shop_id, karigar_id=karigar.id).order_by(
        KarigarTransaction.transaction_date.asc(), KarigarTransaction.id.asc()
    ).all()
    balance = Decimal("0")
    result = []
    for tx in rows:
        debit = money(tx.debit_amount)
        credit = money(tx.credit_amount)
        balance += debit - credit
        result.append({"tx": tx, "debit": debit, "credit": credit, "balance": balance})
    return result


@karigar_bp.route("/karigar")
@login_required
def dashboard():
    shop_id = current_shop_id()
    karigars = Karigar.query.filter_by(shop_id=shop_id).all()
    total_karigars = len(karigars)

    udhar_given = money(db.session.query(func.coalesce(func.sum(KarigarTransaction.debit_amount), 0)).filter(
        KarigarTransaction.shop_id == shop_id,
        KarigarTransaction.transaction_type == "udhar_given",
    ).scalar())
    salary_paid = money(db.session.query(func.coalesce(func.sum(KarigarTransaction.debit_amount), 0)).filter(
        KarigarTransaction.shop_id == shop_id,
        KarigarTransaction.transaction_type == "salary_paid",
    ).scalar())
    received = money(db.session.query(func.coalesce(func.sum(KarigarTransaction.credit_amount), 0)).filter(
        KarigarTransaction.shop_id == shop_id,
        KarigarTransaction.transaction_type == "payment_received",
    ).scalar())
    outstanding = sum((karigar_balance(k) for k in karigars), Decimal("0"))

    month_start = date.today().replace(day=1)
    this_month = money(db.session.query(func.coalesce(func.sum(KarigarTransaction.debit_amount), 0)).filter(
        KarigarTransaction.shop_id == shop_id,
        KarigarTransaction.transaction_date >= month_start,
        KarigarTransaction.transaction_type.in_(["salary_paid", "udhar_given"]),
    ).scalar())

    balances = [(k, karigar_balance(k)) for k in karigars]
    balances.sort(key=lambda item: item[1], reverse=True)
    return render_template("karigar/dashboard.html", total_karigars=total_karigars,
                           udhar_given=udhar_given, salary_paid=salary_paid,
                           received=received, outstanding=outstanding,
                           this_month=this_month, karigar_balances=balances[:10])


@karigar_bp.route("/karigar/all")
@login_required
def index():
    shop_id = current_shop_id()
    q = (request.args.get("q") or "").strip()
    status = (request.args.get("status") or "all").strip()
    query = Karigar.query.filter_by(shop_id=shop_id)
    if q:
        like = f"%{q}%"
        query = query.filter(or_(Karigar.name.ilike(like), Karigar.mobile.ilike(like), Karigar.work_type.ilike(like)))
    if status in ("active", "inactive"):
        query = query.filter_by(status=status)
    karigars = query.order_by(Karigar.name.asc()).all()
    return render_template("karigar/index.html", karigars=karigars, q=q, status=status,
                           balances={k.id: karigar_balance(k) for k in karigars})


@karigar_bp.route("/karigar/add")
@login_required
def add():
    return render_template("karigar/form.html", karigar=None, today=date.today())


@karigar_bp.route("/karigar/save", methods=["POST"])
@login_required
def save():
    shop_id = current_shop_id()
    karigar_id = request.form.get("karigar_id", type=int)
    name = (request.form.get("name") or "").strip()
    mobile = (request.form.get("mobile") or "").strip()
    if not name or not mobile:
        flash("Karigar name and mobile number are required.", "danger")
        return redirect(url_for("karigar.add"))

    if karigar_id:
        karigar = get_shop_record_or_404(Karigar, karigar_id)
        action = "karigar_updated"
    else:
        karigar = Karigar(shop_id=shop_id)
        db.session.add(karigar)
        action = "karigar_created"

    karigar.name = name
    karigar.mobile = mobile
    karigar.address = (request.form.get("address") or "").strip()
    karigar.joining_date = parse_date(request.form.get("joining_date"), date.today())
    karigar.work_type = (request.form.get("work_type") or "").strip()
    karigar.salary_type = (request.form.get("salary_type") or "monthly").strip()
    karigar.daily_salary = money(request.form.get("daily_salary"))
    karigar.monthly_salary = money(request.form.get("monthly_salary"))
    karigar.notes = (request.form.get("notes") or "").strip()
    karigar.status = "inactive" if request.form.get("status") == "inactive" else "active"

    opening_balance = money(request.form.get("opening_balance"))
    if not karigar_id:
        karigar.opening_balance = opening_balance
    else:
        opening = KarigarTransaction.query.filter_by(shop_id=shop_id, karigar_id=karigar.id, transaction_type="opening_balance").first()
        if opening:
            opening.debit_amount = max(opening_balance, Decimal("0"))
            opening.credit_amount = max(-opening_balance, Decimal("0"))
            opening.transaction_date = karigar.joining_date
        karigar.opening_balance = opening_balance

    db.session.flush()
    if not karigar_id:
        if opening_balance != 0:
            tx = KarigarTransaction(
                shop_id=shop_id, karigar_id=karigar.id, transaction_type="opening_balance",
                transaction_date=karigar.joining_date,
                debit_amount=max(opening_balance, Decimal("0")),
                credit_amount=max(-opening_balance, Decimal("0")),
                description="Opening balance",
                created_by_user_id=current_user.id,
            )
            db.session.add(tx)
    db.session.flush()
    log_action(shop_id, current_user.id, action, "karigar", karigar.id, karigar.name)
    db.session.commit()
    flash(f"Karigar '{karigar.name}' saved successfully.", "success")
    return redirect(url_for("karigar.detail", karigar_id=karigar.id))


@karigar_bp.route("/karigar/<int:karigar_id>")
@login_required
def detail(karigar_id):
    shop_id = current_shop_id()
    karigar = get_shop_record_or_404(Karigar, karigar_id)
    ledger = ledger_rows(shop_id, karigar)[-8:]
    salaries = KarigarSalary.query.filter_by(shop_id=shop_id, karigar_id=karigar.id).order_by(
        KarigarSalary.salary_year.desc(), KarigarSalary.salary_month.desc()
    ).limit(6).all()
    return render_template("karigar/detail.html", karigar=karigar, balance=karigar_balance(karigar), ledger=ledger, salaries=salaries)


@karigar_bp.route("/karigar/<int:karigar_id>/edit")
@login_required
def edit(karigar_id):
    karigar = get_shop_record_or_404(Karigar, karigar_id)
    return render_template("karigar/form.html", karigar=karigar, today=date.today())


@karigar_bp.route("/karigar/<int:karigar_id>/delete", methods=["POST"])
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def delete(karigar_id):
    shop_id = current_shop_id()
    karigar = get_shop_record_or_404(Karigar, karigar_id)
    if KarigarTransaction.query.filter_by(shop_id=shop_id, karigar_id=karigar.id).count() > 1:
        flash("Cannot delete a karigar with transaction history. Mark it inactive instead.", "danger")
        return redirect(url_for("karigar.detail", karigar_id=karigar.id))
    if KarigarSalary.query.filter_by(shop_id=shop_id, karigar_id=karigar.id).first():
        flash("Cannot delete a karigar with salary records. Mark it inactive instead.", "danger")
        return redirect(url_for("karigar.detail", karigar_id=karigar.id))
    log_action(shop_id, current_user.id, "karigar_deleted", "karigar", karigar.id, karigar.name)
    db.session.delete(karigar)
    db.session.commit()
    flash(f"Karigar '{karigar.name}' deleted.", "success")
    return redirect(url_for("karigar.index"))


@karigar_bp.route("/karigar/ledger")
@login_required
def ledger_list():
    shop_id = current_shop_id()
    karigars = Karigar.query.filter_by(shop_id=shop_id).order_by(Karigar.name.asc()).all()
    return render_template("karigar/ledger_list.html", karigars=karigars,
                           balances={k.id: karigar_balance(k) for k in karigars})


@karigar_bp.route("/karigar/ledger/<int:karigar_id>")
@login_required
def ledger(karigar_id):
    shop_id = current_shop_id()
    karigar = get_shop_record_or_404(Karigar, karigar_id)
    return render_template("karigar/ledger.html", karigar=karigar,
                           ledger=ledger_rows(shop_id, karigar),
                           balance=karigar_balance(karigar))


@karigar_bp.route("/karigar/udhar", methods=["GET", "POST"])
@login_required
def udhar():
    shop_id = current_shop_id()
    if request.method == "POST":
        karigar = get_shop_record_or_404(Karigar, request.form.get("karigar_id", type=int))
        amount = money(request.form.get("amount"))
        if amount <= 0:
            flash("Udhar amount must be greater than zero.", "danger")
            return redirect(url_for("karigar.udhar"))
        try:
            receipt_path = save_receipt(request.files.get("receipt"), shop_id)
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("karigar.udhar"))
        tx = KarigarTransaction(
            shop_id=shop_id, karigar_id=karigar.id, transaction_type="udhar_given",
            transaction_date=parse_date(request.form.get("transaction_date")), debit_amount=amount,
            credit_amount=0, payment_method=request.form.get("payment_method") or "cash",
            reference_number=(request.form.get("reference_number") or "").strip(),
            description=(request.form.get("description") or "Udhar / advance given").strip(),
            receipt_path=receipt_path, created_by_user_id=current_user.id,
        )
        db.session.add(tx)
        db.session.flush()
        log_action(shop_id, current_user.id, "karigar_udhar_given", "karigar", karigar.id,
                   f"{karigar.name}: {amount}")
        db.session.commit()
        flash(f"Udhar of {amount} recorded for {karigar.name}.", "success")
        return redirect(url_for("karigar.ledger", karigar_id=karigar.id))
    karigars = Karigar.query.filter_by(shop_id=shop_id, status="active").order_by(Karigar.name.asc()).all()
    return render_template("karigar/transaction_form.html", mode="udhar", karigars=karigars,
                           today=date.today(), selected_id=request.args.get("karigar_id", type=int))


@karigar_bp.route("/karigar/salary", methods=["GET", "POST"])
@login_required
def salary():
    shop_id = current_shop_id()
    if request.method == "POST":
        karigar = get_shop_record_or_404(Karigar, request.form.get("karigar_id", type=int))
        month = request.form.get("salary_month", type=int)
        year = request.form.get("salary_year", type=int)
        if not month or not year or month < 1 or month > 12:
            flash("Select a valid salary period.", "danger")
            return redirect(url_for("karigar.salary"))
        existing = KarigarSalary.query.filter_by(shop_id=shop_id, karigar_id=karigar.id,
                                                 salary_month=month, salary_year=year).first()
        if existing:
            flash("A salary record already exists for this karigar and period. Use the Pay button for multiple payments.", "danger")
            return redirect(url_for("karigar.salary"))

        working_days = money(request.form.get("working_days"))
        daily_rate = money(request.form.get("daily_rate") or karigar.daily_salary)
        extra = money(request.form.get("extra_work_payment"))
        bonus = money(request.form.get("bonus"))
        deduction = money(request.form.get("deduction"))
        advance = money(request.form.get("advance_adjustment"))
        final_amount = max(Decimal("0"), (working_days * daily_rate) + extra + bonus - deduction - advance)

        salary_record = KarigarSalary(
            shop_id=shop_id, karigar_id=karigar.id,
            salary_type=request.form.get("salary_type") or karigar.salary_type,
            salary_month=month, salary_year=year, working_days=working_days,
            daily_rate=daily_rate, extra_work_payment=extra, bonus=bonus,
            deduction=deduction, advance_adjustment=advance, final_amount=final_amount,
            paid_amount=0, status="pending", notes=(request.form.get("notes") or "").strip(),
            created_by_user_id=current_user.id,
        )
        db.session.add(salary_record)
        db.session.flush()

        payment_amount = money(request.form.get("payment_amount"))
        if payment_amount > 0:
            if payment_amount > final_amount:
                flash("Payment amount cannot exceed the final salary amount.", "danger")
                db.session.rollback()
                return redirect(url_for("karigar.salary"))
            tx = KarigarTransaction(
                shop_id=shop_id, karigar_id=karigar.id, salary_id=salary_record.id,
                transaction_type="salary_paid", transaction_date=parse_date(request.form.get("payment_date")),
                debit_amount=payment_amount, credit_amount=0,
                payment_method=request.form.get("payment_method") or "cash",
                reference_number=(request.form.get("reference_number") or "").strip(),
                description=f"Salary payment for {month:02d}/{year}",
                created_by_user_id=current_user.id,
            )
            db.session.add(tx)
            salary_record.paid_amount = payment_amount
            salary_record.status = "paid" if payment_amount >= final_amount else "partial"

        db.session.flush()
        log_action(shop_id, current_user.id, "karigar_salary_created", "karigar_salary", salary_record.id,
                   f"{karigar.name}: {month}/{year} final={final_amount}")
        db.session.commit()
        flash("Salary record created successfully.", "success")
        return redirect(url_for("karigar.detail", karigar_id=karigar.id))

    karigars = Karigar.query.filter_by(shop_id=shop_id, status="active").order_by(Karigar.name.asc()).all()
    salaries = KarigarSalary.query.filter_by(shop_id=shop_id).order_by(
        KarigarSalary.salary_year.desc(), KarigarSalary.salary_month.desc(), KarigarSalary.id.desc()
    ).limit(20).all()
    return render_template("karigar/salary_form.html", karigars=karigars, salaries=salaries,
                           today=date.today(), selected_id=request.args.get("karigar_id", type=int))


@karigar_bp.route("/karigar/salary/<int:salary_id>/pay", methods=["POST"])
@login_required
def salary_pay(salary_id):
    shop_id = current_shop_id()
    salary_record = db.session.query(KarigarSalary).filter_by(id=salary_id, shop_id=shop_id).first()
    if not salary_record:
        abort(404)
    karigar = get_shop_record_or_404(Karigar, salary_record.karigar_id)
    amount = money(request.form.get("amount"))
    remaining = salary_record.remaining_amount
    if amount <= 0 or amount > remaining:
        flash("Payment amount must be greater than zero and not exceed the remaining salary.", "danger")
        return redirect(url_for("karigar.salary"))
    tx = KarigarTransaction(
        shop_id=shop_id, karigar_id=karigar.id, salary_id=salary_record.id,
        transaction_type="salary_paid", transaction_date=parse_date(request.form.get("payment_date")),
        debit_amount=amount, credit_amount=0,
        payment_method=request.form.get("payment_method") or "cash",
        reference_number=(request.form.get("reference_number") or "").strip(),
        description=f"Salary payment for {salary_record.salary_month:02d}/{salary_record.salary_year}",
        created_by_user_id=current_user.id,
    )
    db.session.add(tx)
    salary_record.paid_amount = money(salary_record.paid_amount) + amount
    salary_record.status = "paid" if salary_record.paid_amount >= salary_record.final_amount else "partial"
    log_action(shop_id, current_user.id, "karigar_salary_payment", "karigar_salary", salary_record.id,
               f"{karigar.name}: {amount}")
    db.session.commit()
    flash("Salary payment recorded.", "success")
    return redirect(url_for("karigar.salary"))


@karigar_bp.route("/karigar/receive", methods=["GET", "POST"])
@login_required
def receive():
    shop_id = current_shop_id()
    if request.method == "POST":
        karigar = get_shop_record_or_404(Karigar, request.form.get("karigar_id", type=int))
        amount = money(request.form.get("amount"))
        if amount <= 0:
            flash("Received amount must be greater than zero.", "danger")
            return redirect(url_for("karigar.receive"))
        balance = karigar_balance(karigar)
        if amount > balance:
            flash("Received amount cannot exceed the current outstanding balance.", "danger")
            return redirect(url_for("karigar.receive"))
        tx = KarigarTransaction(
            shop_id=shop_id, karigar_id=karigar.id, transaction_type="payment_received",
            transaction_date=parse_date(request.form.get("transaction_date")), debit_amount=0,
            credit_amount=amount, payment_method=request.form.get("payment_method") or "cash",
            reference_number=(request.form.get("reference_number") or "").strip(),
            description=(request.form.get("notes") or "Udhar recovered / payment received").strip(),
            created_by_user_id=current_user.id,
        )
        db.session.add(tx)
        db.session.flush()
        log_action(shop_id, current_user.id, "karigar_payment_received", "karigar", karigar.id,
                   f"{karigar.name}: {amount}")
        db.session.commit()
        flash(f"Payment of {amount} received from {karigar.name}.", "success")
        return redirect(url_for("karigar.ledger", karigar_id=karigar.id))
    karigars = Karigar.query.filter_by(shop_id=shop_id, status="active").order_by(Karigar.name.asc()).all()
    return render_template("karigar/transaction_form.html", mode="receive", karigars=karigars,
                           today=date.today(), selected_id=request.args.get("karigar_id", type=int))


@karigar_bp.route("/karigar/history")
@login_required
def history():
    shop_id = current_shop_id()
    type_filter = (request.args.get("type") or "all").strip()
    query = KarigarTransaction.query.filter_by(shop_id=shop_id)
    if type_filter != "all":
        query = query.filter_by(transaction_type=type_filter)
    transactions = query.order_by(KarigarTransaction.transaction_date.desc(), KarigarTransaction.id.desc()).limit(200).all()
    karigar_ids = {tx.karigar_id for tx in transactions}
    karigars = {k.id: k for k in Karigar.query.filter(Karigar.id.in_(karigar_ids)).all()} if karigar_ids else {}
    return render_template("karigar/history.html", transactions=transactions, karigars=karigars,
                           type_filter=type_filter)


@karigar_bp.route("/karigar/reports")
@login_required
def reports():
    shop_id = current_shop_id()
    start = parse_date(request.args.get("start"), date.today().replace(day=1))
    end = parse_date(request.args.get("end"), date.today())
    rows = db.session.query(
        KarigarTransaction.transaction_type,
        func.coalesce(func.sum(KarigarTransaction.debit_amount), 0).label("debit"),
        func.coalesce(func.sum(KarigarTransaction.credit_amount), 0).label("credit"),
    ).filter(
        KarigarTransaction.shop_id == shop_id,
        KarigarTransaction.transaction_date >= start,
        KarigarTransaction.transaction_date <= end,
    ).group_by(KarigarTransaction.transaction_type).all()
    summary = {row.transaction_type: {"debit": money(row.debit), "credit": money(row.credit)} for row in rows}
    karigars = Karigar.query.filter_by(shop_id=shop_id).order_by(Karigar.name.asc()).all()
    return render_template("karigar/reports.html", summary=summary, karigars=karigars,
                           balances={k.id: karigar_balance(k) for k in karigars},
                           start=start, end=end)


@karigar_bp.route("/karigar/receipt/<int:transaction_id>")
@login_required
def receipt(transaction_id):
    shop_id = current_shop_id()
    tx = db.session.query(KarigarTransaction).filter_by(id=transaction_id, shop_id=shop_id).first()
    if not tx or not tx.receipt_path:
        abort(404)
    return send_from_directory(str(Path(current_app.config["UPLOAD_FOLDER"])), tx.receipt_path)
