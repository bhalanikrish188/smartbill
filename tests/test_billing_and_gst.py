from decimal import Decimal
from models.billing import Invoice
from models.catalog import Product
from models.customer import Customer
from models.ledger import CustomerLedger
from services.invoice_calc import calculate_invoice_totals
from tests.conftest import register_shop


def test_gst_calculation_intra_and_inter_state():
    items = [
        {
            "product_id": 1,
            "product_name": "Item A",
            "sku": "A1",
            "unit": "PCS",
            "quantity": 2,
            "unit_price": "1000.00",
            "discount_type": "percent",
            "discount_value": "10",
            "gst_rate": "18",
        }
    ]
    # Gross = 2000, 10% item disc = 200, taxable = 1800, 18% GST = 324 (CGST 162 + SGST 162) -> 2124.00
    intra = calculate_invoice_totals(items, supply_type="intra_state", rounding_mode="nearest")
    assert intra.subtotal == Decimal("2000.00")
    assert intra.item_discount_total == Decimal("200.00")
    assert intra.taxable_amount == Decimal("1800.00")
    assert intra.cgst_amount == Decimal("162.00")
    assert intra.sgst_amount == Decimal("162.00")
    assert intra.igst_amount == Decimal("0.00")
    assert intra.grand_total == Decimal("2124.00")

    inter = calculate_invoice_totals(items, supply_type="inter_state", bill_discount_type="flat", bill_discount_value="100")
    # Taxable = 1700, IGST 18% = 306 -> 2006.00
    assert inter.taxable_amount == Decimal("1700.00")
    assert inter.igst_amount == Decimal("306.00")
    assert inter.cgst_amount == Decimal("0.00")
    assert inter.grand_total == Decimal("2006.00")


def test_billing_flow_stock_deduction_immutability_and_cancellation(app, client):
    register_shop(client, "BillMart", "Owner", "bill@mart.com", state_code="27", prefix="BM")

    client.post(
        "/products/save",
        data={"name": "Laptop Stand", "sku": "LS-10", "selling_price": "1000", "gst_rate": "18", "stock_qty": "10", "unit": "PCS"},
        follow_redirects=True,
    )
    client.post(
        "/customers/save",
        data={"name": "Rohan Das", "phone": "9876501234", "state_code": "27", "email": "rohan@example.com"},
        follow_redirects=True,
    )

    with app.app_context():
        prod = Product.query.filter_by(sku="LS-10").first()
        cust = Customer.query.filter_by(name="Rohan Das").first()
        prod_id, cust_id = prod.id, cust.id

    # Finalize partial-payment invoice (qty 2 * 1000 + 18% = 2360; paid 1000 -> due 1360)
    resp = client.post(
        "/api/billing/save",
        json={
            "action": "finalize",
            "customer_id": cust_id,
            "supply_type": "intra_state",
            "payment_method": "upi",
            "paid_amount": 1000,
            "items": [{"product_id": prod_id, "quantity": 2, "unit_price": 1000, "gst_rate": 18}],
        },
    )
    assert resp.status_code == 201
    inv_data = resp.get_json()
    inv_id = inv_data["invoice_id"]
    assert inv_data["invoice_number"] == "BM-00001"

    with app.app_context():
        from extensions import db
        prod = db.session.get(Product, prod_id)
        cust = db.session.get(Customer, cust_id)
        inv = db.session.get(Invoice, inv_id)
        assert Decimal(str(prod.stock_qty)) == Decimal("8.000")
        assert Decimal(str(inv.grand_total)) == Decimal("2360.00")
        assert Decimal(str(inv.balance_due)) == Decimal("1360.00")
        assert inv.payment_status == Invoice.PAY_PARTIAL
        assert Decimal(str(cust.outstanding_balance)) == Decimal("1360.00")

    # Attempting to edit finalized invoice via draft_id must be rejected (409)
    edit_attempt = client.post(
        "/api/billing/save",
        json={
            "draft_id": inv_id,
            "action": "finalize",
            "customer_id": cust_id,
            "items": [{"product_id": prod_id, "quantity": 1, "unit_price": 1000, "gst_rate": 18}],
        },
    )
    assert edit_attempt.status_code == 409

    # Record remaining payment of 1360
    pay_resp = client.post(
        f"/invoices/{inv_id}/payment",
        data={"amount": "1360.00", "payment_method": "cash"},
        follow_redirects=True,
    )
    assert pay_resp.status_code == 200
    with app.app_context():
        from extensions import db
        inv = db.session.get(Invoice, inv_id)
        cust = db.session.get(Customer, cust_id)
        assert inv.payment_status == Invoice.PAY_PAID
        assert Decimal(str(inv.balance_due)) == Decimal("0.00")
        assert Decimal(str(cust.outstanding_balance)) == Decimal("0.00")

    # Cancel invoice -> Credit Note issued, stock restored to 10, original items preserved
    cancel_resp = client.post(
        f"/invoices/{inv_id}/cancel",
        data={"reason": "Customer returned goods"},
        follow_redirects=True,
    )
    assert cancel_resp.status_code == 200
    with app.app_context():
        from extensions import db
        inv = db.session.get(Invoice, inv_id)
        prod = db.session.get(Product, prod_id)
        assert inv.status == Invoice.STATUS_CANCELLED
        assert inv.credit_note_number == "CN-00001"
        assert len(inv.items) == 1
        assert Decimal(str(prod.stock_qty)) == Decimal("10.000")


def test_barcode_lookup_duplicate_prevention_and_label(app, client):
    register_shop(client, "ScanMart", "Owner", "scan@mart.com", state_code="27", prefix="SC")

    first = client.post(
        "/products/save",
        data={
            "name": "Barcode Item",
            "sku": "BAR-1",
            "barcode": "8901234567890",
            "selling_price": "250",
            "gst_rate": "18",
            "stock_qty": "5",
            "unit": "PCS",
        },
        follow_redirects=True,
    )
    assert first.status_code == 200

    lookup = client.get("/api/products/barcode?barcode=8901234567890")
    assert lookup.status_code == 200
    assert lookup.get_json()["product"]["name"] == "Barcode Item"

    duplicate = client.post(
        "/products/save",
        data={
            "name": "Duplicate Barcode",
            "sku": "BAR-2",
            "barcode": "8901234567890",
            "selling_price": "300",
            "gst_rate": "18",
            "stock_qty": "5",
            "unit": "PCS",
        },
        follow_redirects=True,
    )
    assert duplicate.status_code == 200

    with app.app_context():
        duplicate_product = Product.query.filter_by(sku="BAR-2").first()
        assert duplicate_product is None
        labeled_product = Product.query.filter_by(sku="BAR-1").first()
        label = client.get(f"/products/{labeled_product.id}/barcode-label")
        assert label.status_code == 200
        assert label.mimetype == "application/pdf"


def test_barcode_not_found_returns_product_not_found(app, client):
    register_shop(client, "MissingScan", "Owner", "missing@scan.com", state_code="27", prefix="MS")

    response = client.get("/api/products/barcode?barcode=000000000000")
    assert response.status_code == 404
    assert response.get_json()["error"] == "Product Not Found"


def test_completed_invoice_delete_is_blocked_and_cancellation_creates_reversal(app, client):
    register_shop(client, "SafeBill", "Owner", "safe@bill.com", state_code="27", prefix="SAFE")
    client.post(
        "/products/save",
        data={"name": "Safe Item", "sku": "SAFE-1", "selling_price": "100", "gst_rate": "18", "stock_qty": "5"},
        follow_redirects=True,
    )
    client.post(
        "/customers/save",
        data={"name": "Safe Customer", "phone": "9876501111", "state_code": "27"},
        follow_redirects=True,
    )

    with app.app_context():
        product = Product.query.filter_by(sku="SAFE-1").first()
        customer = Customer.query.filter_by(name="Safe Customer").first()

    save = client.post(
        "/api/billing/save",
        json={
            "action": "finalize",
            "customer_id": customer.id,
            "payment_method": "cash",
            "paid_amount": 50,
            "items": [{"product_id": product.id, "quantity": 1, "unit_price": 100, "gst_rate": 18}],
        },
    )
    invoice_id = save.get_json()["invoice_id"]

    delete = client.post(f"/invoices/{invoice_id}/delete", follow_redirects=True)
    assert delete.status_code == 200
    with app.app_context():
        assert db_get(Invoice, invoice_id) is not None

    cancel = client.post(
        f"/invoices/{invoice_id}/cancel",
        data={"reason": "Customer cancelled purchase"},
        follow_redirects=True,
    )
    assert cancel.status_code == 200
    with app.app_context():
        invoice = db_get(Invoice, invoice_id)
        customer = db_get(Customer, customer.id)
        reversal = CustomerLedger.query.filter_by(
            shop_id=invoice.shop_id,
            invoice_id=invoice.id,
            transaction_key=f"invoice-cancel-reversal-{invoice.id}",
        ).first()
        assert reversal is not None
        assert reversal.entry_type == "credit"
        assert reversal.credit_amount == Decimal("68.00")
        assert customer.outstanding_balance == Decimal("0.00")


def db_get(model, record_id):
    from extensions import db
    return db.session.get(model, record_id)
