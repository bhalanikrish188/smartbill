import csv
import io
from datetime import date, timedelta
from flask import Blueprint, Response, render_template, request
from flask_login import login_required
from sqlalchemy import func
from extensions import db
from models.billing import Invoice, InvoiceItem, Payment
from models.customer import Customer
from models.user import User
from services.tenant import current_shop_id, role_required

reports_bp = Blueprint("reports", __name__)


def _resolve_range(period: str, date_from_str: str, date_to_str: str):
    today = date.today()
    if date_from_str and date_to_str:
        try:
            return date.fromisoformat(date_from_str), date.fromisoformat(date_to_str)
        except ValueError:
            pass
    if period == "daily":
        return today, today
    if period == "weekly":
        return today - timedelta(days=6), today
    if period == "yearly":
        return today.replace(month=1, day=1), today
    # default monthly
    return today.replace(day=1), today


def _gather_report_data(shop_id: int, start_date: date, end_date: date):
    base_inv = [
        Invoice.shop_id == shop_id,
        Invoice.status == Invoice.STATUS_FINALIZED,
        Invoice.invoice_date >= start_date,
        Invoice.invoice_date <= end_date,
    ]

    summary_row = (
        db.session.query(
            func.count(Invoice.id),
            func.coalesce(func.sum(Invoice.taxable_amount), 0),
            func.coalesce(func.sum(Invoice.cgst_amount), 0),
            func.coalesce(func.sum(Invoice.sgst_amount), 0),
            func.coalesce(func.sum(Invoice.igst_amount), 0),
            func.coalesce(func.sum(Invoice.tax_total), 0),
            func.coalesce(func.sum(Invoice.grand_total), 0),
            func.coalesce(func.sum(Invoice.paid_amount), 0),
            func.coalesce(func.sum(Invoice.balance_due), 0),
        )
        .filter(*base_inv)
        .first()
    )

    daily_sales = (
        db.session.query(
            Invoice.invoice_date,
            func.count(Invoice.id).label("inv_count"),
            func.coalesce(func.sum(Invoice.taxable_amount), 0).label("taxable"),
            func.coalesce(func.sum(Invoice.tax_total), 0).label("tax"),
            func.coalesce(func.sum(Invoice.grand_total), 0).label("total"),
        )
        .filter(*base_inv)
        .group_by(Invoice.invoice_date)
        .order_by(Invoice.invoice_date.asc())
        .all()
    )

    product_sales = (
        db.session.query(
            InvoiceItem.product_name_snapshot.label("name"),
            InvoiceItem.sku_snapshot.label("sku"),
            func.coalesce(func.sum(InvoiceItem.quantity), 0).label("qty"),
            func.coalesce(func.sum(InvoiceItem.taxable_value), 0).label("taxable"),
            func.coalesce(func.sum(InvoiceItem.line_total), 0).label("total"),
        )
        .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
        .filter(*base_inv)
        .group_by(InvoiceItem.product_name_snapshot, InvoiceItem.sku_snapshot)
        .order_by(func.sum(InvoiceItem.line_total).desc())
        .all()
    )

    customer_sales = (
        db.session.query(
            Customer.name,
            Customer.phone,
            func.count(Invoice.id).label("inv_count"),
            func.coalesce(func.sum(Invoice.grand_total), 0).label("total"),
            func.coalesce(func.sum(Invoice.balance_due), 0).label("balance"),
        )
        .join(Customer, Customer.id == Invoice.customer_id)
        .filter(*base_inv)
        .group_by(Customer.id, Customer.name, Customer.phone)
        .order_by(func.sum(Invoice.grand_total).desc())
        .all()
    )

    payment_methods = (
        db.session.query(
            Payment.payment_method,
            func.count(Payment.id).label("tx_count"),
            func.coalesce(func.sum(Payment.amount), 0).label("amount"),
        )
        .join(Invoice, Invoice.id == Payment.invoice_id)
        .filter(
            Payment.shop_id == shop_id,
            Invoice.status == Invoice.STATUS_FINALIZED,
            func.date(Payment.paid_at) >= start_date,
            func.date(Payment.paid_at) <= end_date,
        )
        .group_by(Payment.payment_method)
        .all()
    )

    employee_sales = (
        db.session.query(
            User.full_name,
            User.role,
            func.count(Invoice.id).label("inv_count"),
            func.coalesce(func.sum(Invoice.grand_total), 0).label("total"),
        )
        .join(User, User.id == Invoice.created_by_user_id)
        .filter(*base_inv)
        .group_by(User.id, User.full_name, User.role)
        .order_by(func.sum(Invoice.grand_total).desc())
        .all()
    )

    gst_breakdown = (
        db.session.query(
            InvoiceItem.gst_rate,
            func.coalesce(func.sum(InvoiceItem.taxable_value), 0).label("taxable"),
            func.coalesce(func.sum(InvoiceItem.cgst_amount), 0).label("cgst"),
            func.coalesce(func.sum(InvoiceItem.sgst_amount), 0).label("sgst"),
            func.coalesce(func.sum(InvoiceItem.igst_amount), 0).label("igst"),
        )
        .join(Invoice, Invoice.id == InvoiceItem.invoice_id)
        .filter(*base_inv)
        .group_by(InvoiceItem.gst_rate)
        .order_by(InvoiceItem.gst_rate.asc())
        .all()
    )

    return {
        "summary": {
            "count": summary_row[0] or 0,
            "taxable": float(summary_row[1] or 0),
            "cgst": float(summary_row[2] or 0),
            "sgst": float(summary_row[3] or 0),
            "igst": float(summary_row[4] or 0),
            "tax_total": float(summary_row[5] or 0),
            "grand_total": float(summary_row[6] or 0),
            "paid_amount": float(summary_row[7] or 0),
            "balance_due": float(summary_row[8] or 0),
        },
        "daily_sales": daily_sales,
        "product_sales": product_sales,
        "customer_sales": customer_sales,
        "payment_methods": payment_methods,
        "employee_sales": employee_sales,
        "gst_breakdown": gst_breakdown,
    }


@reports_bp.route("/reports")
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def index():
    shop_id = current_shop_id()
    period = request.args.get("period", "monthly")
    date_from_str = (request.args.get("date_from") or "").strip()
    date_to_str = (request.args.get("date_to") or "").strip()
    start_date, end_date = _resolve_range(period, date_from_str, date_to_str)

    data = _gather_report_data(shop_id, start_date, end_date)
    chart_payload = {
        "daily_labels": [r[0].strftime("%d %b") for r in data["daily_sales"]],
        "daily_totals": [float(r[4]) for r in data["daily_sales"]],
        "pay_labels": [r[0].replace("_", " ").title() for r in data["payment_methods"]],
        "pay_totals": [float(r[2]) for r in data["payment_methods"]],
    }

    return render_template(
        "reports/index.html",
        period=period,
        start_date=start_date.isoformat(),
        end_date=end_date.isoformat(),
        report=data,
        chart_payload=chart_payload,
    )


@reports_bp.route("/reports/export/<report_type>.csv")
@role_required(User.ROLE_OWNER, User.ROLE_MANAGER)
def export_csv(report_type: str):
    shop_id = current_shop_id()
    period = request.args.get("period", "monthly")
    start_date, end_date = _resolve_range(
        period,
        (request.args.get("date_from") or "").strip(),
        (request.args.get("date_to") or "").strip(),
    )
    data = _gather_report_data(shop_id, start_date, end_date)

    buf = io.StringIO()
    writer = csv.writer(buf)

    if report_type == "sales":
        writer.writerow(["Date", "Invoices", "Taxable Value", "GST Total", "Grand Total"])
        for row in data["daily_sales"]:
            writer.writerow([row[0].isoformat(), row[1], f"{row[2]:.2f}", f"{row[3]:.2f}", f"{row[4]:.2f}"])
    elif report_type == "gst":
        writer.writerow(["GST Rate %", "Taxable Value", "CGST", "SGST", "IGST", "Total Tax"])
        for row in data["gst_breakdown"]:
            tot_tax = float(row[2]) + float(row[3]) + float(row[4])
            writer.writerow([f"{row[0]}%", f"{row[1]:.2f}", f"{row[2]:.2f}", f"{row[3]:.2f}", f"{row[4]:.2f}", f"{tot_tax:.2f}"])
    elif report_type == "products":
        writer.writerow(["Product", "SKU", "Qty Sold", "Taxable Value", "Revenue"])
        for row in data["product_sales"]:
            writer.writerow([row[0], row[1], f"{row[2]:.3f}", f"{row[3]:.2f}", f"{row[4]:.2f}"])
    elif report_type == "customers":
        writer.writerow(["Customer", "Phone", "Invoices", "Total Billed", "Balance Due"])
        for row in data["customer_sales"]:
            writer.writerow([row[0], row[1], row[2], f"{row[3]:.2f}", f"{row[4]:.2f}"])
    elif report_type == "payments":
        writer.writerow(["Payment Method", "Transactions", "Amount Collected"])
        for row in data["payment_methods"]:
            writer.writerow([row[0], row[1], f"{row[2]:.2f}"])
    elif report_type == "employees":
        writer.writerow(["Employee", "Role", "Invoices Created", "Sales Total"])
        for row in data["employee_sales"]:
            writer.writerow([row[0], row[1], row[2], f"{row[3]:.2f}"])
    else:
        return Response("Unknown report type", status=404)

    csv_content = buf.getvalue()
    return Response(
        csv_content,
        mimetype="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename=smartbill_{report_type}_{start_date}_{end_date}.csv"
        },
    )
