from datetime import date, datetime, timedelta
from decimal import Decimal
from flask import Blueprint, jsonify, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from extensions import db
from models.billing import Invoice, InvoiceItem
from models.catalog import Product
from models.customer import Customer
from models.warranty import Warranty
from models.returns import ReturnExchange
from models.staff import StaffEmployee, StaffAttendance
from models.ledger import CustomerLedger
from models.offers import CouponOffer, CouponUsage
from services.tenant import current_shop_id

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/")
def home():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard.index"))
    return redirect(url_for("auth.login"))


@dashboard_bp.route("/dashboard")
@login_required
def index():
    shop_id = current_shop_id()
    today = date.today()
    month_start = today.replace(day=1)

    valid_inv_filter = [
        Invoice.shop_id == shop_id,
        Invoice.status == Invoice.STATUS_FINALIZED,
    ]

    total_sales = db.session.query(func.coalesce(func.sum(Invoice.grand_total), 0)).filter(*valid_inv_filter).scalar()
    today_sales = (
        db.session.query(func.coalesce(func.sum(Invoice.grand_total), 0))
        .filter(*valid_inv_filter, Invoice.invoice_date == today)
        .scalar()
    )
    monthly_sales = (
        db.session.query(func.coalesce(func.sum(Invoice.grand_total), 0))
        .filter(*valid_inv_filter, Invoice.invoice_date >= month_start)
        .scalar()
    )
    pending_payments = (
        db.session.query(func.coalesce(func.sum(Invoice.balance_due), 0))
        .filter(*valid_inv_filter, Invoice.balance_due > 0)
        .scalar()
    )
    total_profit = (
        db.session.query(
            func.coalesce(
                func.sum(
                    InvoiceItem.line_total
                    - (InvoiceItem.quantity * Product.purchase_price)
                ),
                0,
            )
        )
        .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
        .join(Product, Product.id == InvoiceItem.product_id)
        .filter(
            Invoice.shop_id == shop_id,
            Invoice.status == Invoice.STATUS_FINALIZED,
        )
        .scalar()
    )

    total_invoices = Invoice.query.filter_by(shop_id=shop_id).filter(Invoice.status != Invoice.STATUS_CANCELLED).count()
    total_customers = Customer.query.filter_by(shop_id=shop_id).count()
    total_products = Product.query.filter_by(shop_id=shop_id, is_active=True).count()

    warranties = Warranty.query.filter_by(shop_id=shop_id).all()
    active_warranties = sum(1 for warranty in warranties if warranty.display_status == "Active")
    expiring_warranties = sum(1 for warranty in warranties if warranty.display_status == "Expiring Soon")
    total_returns = ReturnExchange.query.filter_by(shop_id=shop_id, record_type="return").count()
    total_exchanges = ReturnExchange.query.filter_by(shop_id=shop_id, record_type="exchange").count()
    total_staff = StaffEmployee.query.filter_by(shop_id=shop_id, status="active").count()
    today_attendance = StaffAttendance.query.filter_by(shop_id=shop_id, attendance_date=today).all()
    today_present = sum(1 for row in today_attendance if row.status == "present")
    today_absent = sum(1 for row in today_attendance if row.status == "absent")

    customer_credit = db.session.query(func.coalesce(func.sum(CustomerLedger.credit_amount), 0)).filter_by(shop_id=shop_id).scalar()
    customer_outstanding = db.session.query(func.coalesce(func.sum(Customer.outstanding_balance), 0)).filter_by(shop_id=shop_id).scalar()
    debit_transactions = CustomerLedger.query.filter_by(shop_id=shop_id, entry_type="debit").count()
    credit_transactions = CustomerLedger.query.filter_by(shop_id=shop_id, entry_type="credit").count()
    offers = CouponOffer.query.filter_by(shop_id=shop_id).all()
    coupon_usages = CouponUsage.query.filter_by(shop_id=shop_id).count()
    coupon_discount = db.session.query(func.coalesce(func.sum(CouponUsage.discount_amount), 0)).filter_by(shop_id=shop_id).scalar()

    recent_invoices = (
        Invoice.query.filter_by(shop_id=shop_id)
        .order_by(Invoice.created_at.desc())
        .limit(8)
        .all()
    )

    top_products = (
        db.session.query(
            InvoiceItem.product_name_snapshot.label("name"),
            func.coalesce(func.sum(InvoiceItem.quantity), 0).label("qty_sold"),
            func.coalesce(func.sum(InvoiceItem.line_total), 0).label("revenue"),
        )
        .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
        .filter(Invoice.shop_id == shop_id, Invoice.status == Invoice.STATUS_FINALIZED)
        .group_by(InvoiceItem.product_name_snapshot)
        .order_by(func.sum(InvoiceItem.line_total).desc())
        .limit(6)
        .all()
    )

    low_stock_products = (
        Product.query.filter(
            Product.shop_id == shop_id,
            Product.is_active.is_(True),
            Product.stock_qty <= Product.low_stock_threshold,
        )
        .order_by(Product.stock_qty.asc())
        .limit(6)
        .all()
    )
    low_stock_alert_count = (
        Product.query.filter(
            Product.shop_id == shop_id,
            Product.is_active.is_(True),
            Product.stock_qty <= Product.low_stock_threshold,
        )
        .count()
    )

    stats = {
        "total_sales": float(Decimal(str(total_sales or 0))),
        "today_sales": float(Decimal(str(today_sales or 0))),
        "monthly_sales": float(Decimal(str(monthly_sales or 0))),
        "pending_payments": float(Decimal(str(pending_payments or 0))),
        "total_profit": float(Decimal(str(total_profit or 0))),
        "total_invoices": total_invoices,
        "total_customers": total_customers,
        "total_products": total_products,
        "active_warranties": active_warranties,
        "expiring_warranties": expiring_warranties,
        "total_returns": total_returns,
        "total_exchanges": total_exchanges,
        "total_staff": total_staff,
        "today_present": today_present,
        "today_absent": today_absent,
        "customer_credit": float(Decimal(str(customer_credit or 0))),
        "customer_outstanding": float(Decimal(str(customer_outstanding or 0))),
        "debit_transactions": debit_transactions,
        "credit_transactions": credit_transactions,
        "total_offers": len(offers),
        "active_offers": sum(1 for offer in offers if offer.is_active and offer.start_date <= today <= offer.end_date),
        "expired_offers": sum(1 for offer in offers if offer.end_date < today),
        "coupon_usages": coupon_usages,
        "coupon_discount": float(Decimal(str(coupon_discount or 0))),
        "low_stock_alert_count": low_stock_alert_count,
    }

    return render_template(
        "dashboard/index.html",
        stats=stats,
        recent_invoices=recent_invoices,
        top_products=top_products,
        low_stock_products=low_stock_products,
        now=datetime.now(),
    )


@dashboard_bp.route("/api/dashboard/charts")
@login_required
def chart_data():
    shop_id = current_shop_id()
    today = date.today()
    start_day = today - timedelta(days=13)

    daily_rows = (
        db.session.query(
            Invoice.invoice_date,
            func.coalesce(func.sum(Invoice.grand_total), 0),
        )
        .filter(
            Invoice.shop_id == shop_id,
            Invoice.status == Invoice.STATUS_FINALIZED,
            Invoice.invoice_date >= start_day,
        )
        .group_by(Invoice.invoice_date)
        .all()
    )
    day_map = {row[0]: float(row[1]) for row in daily_rows}

    labels = []
    sales_series = []
    for offset in range(14):
        d = start_day + timedelta(days=offset)
        labels.append(d.strftime("%d %b"))
        sales_series.append(day_map.get(d, 0.0))

    month_starts = []
    for offset in range(11, -1, -1):
        month_index = today.year * 12 + today.month - 1 - offset
        year, month_zero = divmod(month_index, 12)
        month_starts.append(date(year, month_zero + 1, 1))

    monthly_rows = (
        db.session.query(Invoice.invoice_date, Invoice.grand_total)
        .filter(
            Invoice.shop_id == shop_id,
            Invoice.status == Invoice.STATUS_FINALIZED,
            Invoice.invoice_date >= month_starts[0],
        )
        .all()
    )
    monthly_totals = {}
    for invoice_date, grand_total in monthly_rows:
        key = (invoice_date.year, invoice_date.month)
        monthly_totals[key] = monthly_totals.get(key, 0.0) + float(grand_total or 0)

    monthly_labels = [month.strftime("%b %Y") for month in month_starts]
    monthly_values = [
        monthly_totals.get((month.year, month.month), 0.0)
        for month in month_starts
    ]

    status_rows = (
        db.session.query(Invoice.payment_status, func.count(Invoice.id))
        .filter(Invoice.shop_id == shop_id, Invoice.status == Invoice.STATUS_FINALIZED)
        .group_by(Invoice.payment_status)
        .all()
    )
    status_counts = {k: v for k, v in status_rows}

    return jsonify({
        "sales_trend": {"labels": labels, "values": sales_series},
        "monthly_revenue": {"labels": monthly_labels, "values": monthly_values},
        "payment_status": {
            "paid": status_counts.get(Invoice.PAY_PAID, 0),
            "partially_paid": status_counts.get(Invoice.PAY_PARTIAL, 0),
            "unpaid": status_counts.get(Invoice.PAY_UNPAID, 0),
        },
    })
