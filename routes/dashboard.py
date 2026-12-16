from datetime import date, timedelta
from decimal import Decimal
from flask import Blueprint, jsonify, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from extensions import db
from models.billing import Invoice, InvoiceItem
from models.catalog import Product
from models.customer import Customer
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

    total_invoices = Invoice.query.filter_by(shop_id=shop_id).filter(Invoice.status != Invoice.STATUS_CANCELLED).count()
    total_customers = Customer.query.filter_by(shop_id=shop_id).count()
    total_products = Product.query.filter_by(shop_id=shop_id, is_active=True).count()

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

    stats = {
        "total_sales": float(Decimal(str(total_sales or 0))),
        "today_sales": float(Decimal(str(today_sales or 0))),
        "monthly_sales": float(Decimal(str(monthly_sales or 0))),
        "pending_payments": float(Decimal(str(pending_payments or 0))),
        "total_invoices": total_invoices,
        "total_customers": total_customers,
        "total_products": total_products,
    }

    return render_template(
        "dashboard/index.html",
        stats=stats,
        recent_invoices=recent_invoices,
        top_products=top_products,
        low_stock_products=low_stock_products,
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

    status_rows = (
        db.session.query(Invoice.payment_status, func.count(Invoice.id))
        .filter(Invoice.shop_id == shop_id, Invoice.status == Invoice.STATUS_FINALIZED)
        .group_by(Invoice.payment_status)
        .all()
    )
    status_counts = {k: v for k, v in status_rows}

    return jsonify({
        "sales_trend": {"labels": labels, "values": sales_series},
        "payment_status": {
            "paid": status_counts.get(Invoice.PAY_PAID, 0),
            "partially_paid": status_counts.get(Invoice.PAY_PARTIAL, 0),
            "unpaid": status_counts.get(Invoice.PAY_UNPAID, 0),
        },
    })
