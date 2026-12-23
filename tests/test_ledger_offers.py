from decimal import Decimal
from datetime import date, timedelta

from models.billing import Invoice
from models.catalog import Product
from models.customer import Customer
from models.ledger import CustomerLedger
from models.offers import CouponOffer, CouponUsage
from tests.conftest import register_shop


def test_fixed_and_percentage_coupon_invoice_and_usage(app, client):
    register_shop(client, "CouponLedger", "Owner", "coupon@ledger.com", state_code="27", prefix="CL")
    client.post("/products/save", data={"name":"Router","sku":"RT-1","barcode":"444444444444","selling_price":"2000","gst_rate":"18","stock_qty":"20","unit":"PCS"}, follow_redirects=True)
    client.post("/customers/save", data={"name":"Test Customer","phone":"9876501234","state_code":"27"}, follow_redirects=True)

    with app.app_context():
        product = Product.query.filter_by(sku="RT-1").first()
        customer = Customer.query.filter_by(name="Test Customer").first()

    with app.app_context():
        from extensions import db
        offer = CouponOffer(shop_id=customer.shop_id, offer_id="OFF-TEST-1", offer_name="Save 10", coupon_code="SAVE10", description="Test offer", offer_type="percentage", discount_type="percent", discount_value=10, minimum_purchase=1000, maximum_discount=500, start_date=date.today()-timedelta(days=1), end_date=date.today()+timedelta(days=30), is_active=True)
        db.session.add(offer)
        db.session.commit()

    invoice_response = client.post("/api/billing/save", json={
        "action":"finalize", "customer_id":customer.id, "payment_method":"upi", "paid_amount":200,
        "coupon_code":"SAVE10", "supply_type":"intra_state",
        "items":[{"product_id":product.id,"quantity":2,"unit_price":2000,"gst_rate":18}],
    })
    assert invoice_response.status_code == 201
    invoice_id = invoice_response.get_json()["invoice_id"]

    with app.app_context():
        invoice = db_get(Invoice, invoice_id)
        assert invoice.coupon_code == "SAVE10"
        assert Decimal(str(invoice.coupon_discount)) == Decimal("400.00")
        assert invoice.previous_outstanding == Decimal("0.00")
        assert invoice.grand_total == Decimal("4248.00")
        assert invoice.balance_due == Decimal("4048.00")
        assert invoice.total_customer_outstanding == Decimal("4048.00")
        usage = CouponUsage.query.filter_by(invoice_id=invoice_id).first()
        assert usage is not None
        debit = CustomerLedger.query.filter_by(invoice_id=invoice_id, entry_type="debit").first()
        credit = CustomerLedger.query.filter_by(invoice_id=invoice_id, entry_type="credit").first()
        assert debit is not None and credit is not None


def test_customer_payment_updates_outstanding_and_ledger(app, client):
    register_shop(client, "LedgerStore", "Owner", "ledger@store.com", state_code="27", prefix="LS")
    client.post("/products/save", data={"name":"Cable","sku":"CB-1","barcode":"555555555555","selling_price":"1000","gst_rate":"18","stock_qty":"10"}, follow_redirects=True)
    client.post("/customers/save", data={"name":"Ledger Customer","phone":"9000000001","state_code":"27"}, follow_redirects=True)

    with app.app_context():
        product = Product.query.filter_by(sku="CB-1").first()
        customer = Customer.query.filter_by(name="Ledger Customer").first()

    response = client.post("/api/billing/save", json={
        "action":"finalize", "customer_id":customer.id, "payment_method":"cash", "paid_amount":500,
        "items":[{"product_id":product.id,"quantity":1,"unit_price":1000,"gst_rate":18}],
    })
    assert response.status_code == 201
    invoice_id = response.get_json()["invoice_id"]

    pay = client.post(f"/invoices/{invoice_id}/payment", data={"amount":"300","payment_method":"upi","reference_number":"UPI123"}, follow_redirects=True)
    assert pay.status_code == 200

    with app.app_context():
        invoice = db_get(Invoice, invoice_id)
        customer = db_get(Customer, customer.id)
        assert invoice.paid_amount == Decimal("800.00")
        assert invoice.balance_due == Decimal("380.00")
        assert customer.outstanding_balance == Decimal("380.00")
        ledger = CustomerLedger.query.filter_by(invoice_id=invoice_id).order_by(CustomerLedger.id.asc()).all()
        assert len(ledger) >= 2


def test_ledger_payment_rejects_cross_customer_and_overpayment(app, client):
    register_shop(client, "PaymentGuard", "Owner", "guard@store.com", state_code="27", prefix="PG")
    client.post("/products/save", data={"name":"Guard Cable","sku":"GUARD-1","selling_price":"100","gst_rate":"18","stock_qty":"10"}, follow_redirects=True)
    client.post("/customers/save", data={"name":"Customer A","phone":"9000000001","state_code":"27"}, follow_redirects=True)
    client.post("/customers/save", data={"name":"Customer B","phone":"9000000002","state_code":"27"}, follow_redirects=True)

    with app.app_context():
        product = Product.query.filter_by(sku="GUARD-1").first()
        customer_a = Customer.query.filter_by(name="Customer A").first()
        customer_b = Customer.query.filter_by(name="Customer B").first()

    invoice_response = client.post("/api/billing/save", json={
        "action":"finalize", "customer_id":customer_a.id, "payment_method":"cash", "paid_amount":0,
        "items":[{"product_id":product.id,"quantity":1,"unit_price":100,"gst_rate":18}],
    })
    invoice_id = invoice_response.get_json()["invoice_id"]
    second_invoice = client.post("/api/billing/save", json={
        "action":"finalize", "customer_id":customer_a.id, "payment_method":"cash", "paid_amount":0,
        "items":[{"product_id":product.id,"quantity":1,"unit_price":100,"gst_rate":18}],
    })
    assert second_invoice.status_code == 201

    cross_customer = client.post(
        f"/ledger/customer/{customer_b.id}/payment",
        data={"amount":"50", "invoice_id":str(invoice_id)},
        follow_redirects=True,
    )
    assert cross_customer.status_code == 200
    overpayment = client.post(
        f"/ledger/customer/{customer_a.id}/payment",
        data={"amount":"120", "invoice_id":str(invoice_id)},
        follow_redirects=True,
    )
    assert overpayment.status_code == 200
    with app.app_context():
        invoice = db_get(Invoice, invoice_id)
        assert invoice.paid_amount == Decimal("0.00")


def db_get(model, record_id):
    from extensions import db
    return db.session.get(model, record_id)
