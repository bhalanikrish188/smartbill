from datetime import date
from decimal import Decimal

from models.billing import Invoice, InvoiceItem
from models.catalog import Product
from models.customer import Customer
from models.returns import ReturnExchange
from models.staff import StaffEmployee, StaffAttendance, StaffSalaryPayment
from models.warranty import Warranty
from tests.conftest import register_shop


def test_warranty_crud_and_status(app, client):
    register_shop(client, "WarrantyMart", "Owner", "warranty@mart.com", state_code="27", prefix="WAR")
    client.post("/products/save", data={"name":"Smart TV","sku":"TV-1","barcode":"123456789012","selling_price":"50000","gst_rate":"18","stock_qty":"5"}, follow_redirects=True)
    client.post("/customers/save", data={"name":"Asha Patel","phone":"9876543210","state_code":"27"}, follow_redirects=True)

    with app.app_context():
        customer = Customer.query.filter_by(name="Asha Patel").first()
        product = Product.query.filter_by(sku="TV-1").first()

    response = client.post("/warranty/save", data={
        "customer_id": customer.id,
        "product_id": product.id,
        "serial_number": "SN-TV-1001",
        "purchase_date": "2026-01-01",
        "warranty_start_date": "2026-01-01",
        "warranty_expiry_date": "2027-01-01",
        "status": "active",
        "notes": "Standard warranty",
    }, follow_redirects=True)
    assert response.status_code == 200

    with app.app_context():
        warranty = Warranty.query.filter_by(serial_number="SN-TV-1001").first()
        assert warranty is not None
        assert warranty.warranty_id.startswith("WTY-")
        assert warranty.remaining_days >= 0


def test_return_exchange_stock_and_calculation(app, client):
    register_shop(client, "ReturnMart", "Owner", "return@mart.com", state_code="27", prefix="RET")
    client.post("/products/save", data={"name":"Phone","sku":"PH-1","barcode":"222222222222","selling_price":"10000","gst_rate":"18","stock_qty":"10"}, follow_redirects=True)
    client.post("/products/save", data={"name":"Phone Cover","sku":"CV-1","barcode":"333333333333","selling_price":"500","gst_rate":"18","stock_qty":"10"}, follow_redirects=True)
    client.post("/customers/save", data={"name":"Nikhil Shah","phone":"9876500000","state_code":"27"}, follow_redirects=True)

    with app.app_context():
        phone = Product.query.filter_by(sku="PH-1").first()
        cover = Product.query.filter_by(sku="CV-1").first()
        customer = Customer.query.filter_by(name="Nikhil Shah").first()

    invoice_response = client.post("/api/billing/save", json={
        "action":"finalize", "customer_id":customer.id, "payment_method":"cash", "paid_amount":11800,
        "items":[{"product_id":phone.id,"quantity":1,"unit_price":10000,"gst_rate":18}],
    })
    assert invoice_response.status_code == 201
    invoice_id = invoice_response.get_json()["invoice_id"]

    with app.app_context():
        invoice = db_get(Invoice, invoice_id)
        invoice_item = invoice.items[0]

    response = client.post("/returns/save", data={
        "invoice_id":str(invoice_id),
        "record_type":"exchange",
        "reason":"Wrong Product",
        "refund_method":"upi",
        "notes":"Exchange at counter",
        "invoice_item_id":str(invoice_item.id),
        "quantity":"1",
        "condition":"resalable",
        "exchange_product_id":str(cover.id),
        "exchange_quantity":"2",
    }, follow_redirects=True)
    assert response.status_code == 200

    with app.app_context():
        phone = db_get(Product, phone.id)
        cover = db_get(Product, cover.id)
        record = ReturnExchange.query.first()
        assert Decimal(str(phone.stock_qty)) == Decimal("10.000")
        assert Decimal(str(cover.stock_qty)) == Decimal("8.000")
        assert record.record_type == "exchange"
        assert record.returned_amount == Decimal("11800.00")
        assert record.exchange_amount == Decimal("1180.00")
        assert record.additional_payment == Decimal("0.00")
        assert record.refund_amount == Decimal("10620.00")


def test_staff_attendance_leave_salary(app, client):
    register_shop(client, "StaffMart", "Owner", "staff@mart.com", state_code="27", prefix="STF")
    response = client.post("/staff/employees/save", data={
        "name":"Meera Singh", "mobile":"9999900000", "email":"meera@example.com",
        "address":"Surat", "joining_date":"2026-01-01", "designation":"Cashier",
        "monthly_salary":"30000", "status":"active",
    }, follow_redirects=True)
    assert response.status_code == 200

    with app.app_context():
        employee = StaffEmployee.query.filter_by(name="Meera Singh").first()
        assert employee is not None
        assert employee.employee_id.startswith("EMP-")

    attendance = client.post("/staff/attendance/save", data={
        "attendance_date":"2026-12-17",
        f"status_{employee.id}":"present",
        f"check_in_{employee.id}":"09:00",
        f"check_out_{employee.id}":"18:00",
        f"notes_{employee.id}":"Regular shift",
    }, follow_redirects=True)
    assert attendance.status_code == 200

    salary = client.post("/staff/salary/save", data={
        "month":"2026-12-01", "employee_id":str(employee.id), "present_days":"20",
        "absent_days":"1", "half_days":"1", "leave_days":"1", "additions":"1000", "deductions":"500",
    }, follow_redirects=True)
    assert salary.status_code == 200

    with app.app_context():
        row = StaffSalaryPayment.query.filter_by(employee_id=employee.id).first()
        attendance_row = StaffAttendance.query.filter_by(employee_id=employee.id).first()
        assert row is not None
        assert Decimal(str(row.net_salary)) > Decimal("0")
        assert attendance_row.working_hours == Decimal("9.00")


def db_get(model, record_id):
    from extensions import db
    return db.session.get(model, record_id)
