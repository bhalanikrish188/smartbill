from models.catalog import Product
from models.customer import Customer
from models.billing import Invoice
from tests.conftest import register_shop


def test_product_customer_crud_and_reports_csv(app, client):
    register_shop(client, "ReportShop", "Owner", "rep@shop.com", prefix="REP")

    # Add product & quick-create customer
    client.post(
        "/products/save",
        data={"name": "Coffee Beans", "sku": "CB-1", "selling_price": "400", "gst_rate": "5", "stock_qty": "30", "unit": "KG"},
        follow_redirects=True,
    )
    q_cust = client.post(
        "/api/customers/quick-create",
        json={"name": "Cafe Mocha", "phone": "9876541111", "email": "cafe@example.com"},
    )
    assert q_cust.status_code == 201
    cust_id = q_cust.get_json()["customer"]["id"]

    with app.app_context():
        prod_id = Product.query.filter_by(sku="CB-1").first().id

    # Create finalized invoice
    inv_res = client.post(
        "/api/billing/save",
        json={
            "action": "finalize",
            "customer_id": cust_id,
            "payment_method": "cash",
            "paid_amount": 1050,
            "items": [{"product_id": prod_id, "quantity": 2.5, "unit_price": 400, "gst_rate": 5}],
        },
    )
    assert inv_res.status_code == 201

    # Archiving product referenced in invoice preserves invoice link while hiding active product
    client.post(f"/products/{prod_id}/delete", follow_redirects=True)
    with app.app_context():
        from extensions import db
        assert db.session.get(Product, prod_id).is_active is False

    # Dashboard & reports render & CSV exports work
    dash = client.get("/dashboard")
    assert dash.status_code == 200
    assert b"ReportShop" in dash.data

    charts = client.get("/api/dashboard/charts")
    assert charts.status_code == 200
    assert "sales_trend" in charts.get_json()

    rep = client.get("/reports?period=monthly")
    assert rep.status_code == 200
    assert b"Coffee Beans" in rep.data

    for rtype in ("sales", "gst", "products", "customers", "payments", "employees"):
        csv_resp = client.get(f"/reports/export/{rtype}.csv")
        assert csv_resp.status_code == 200
        assert csv_resp.mimetype == "text/csv"


def test_customer_with_financial_history_cannot_be_deleted(app, client):
    register_shop(client, "HistoryShop", "Owner", "history@shop.com", prefix="HIST")
    client.post(
        "/products/save",
        data={"name": "History Item", "sku": "HIST-1", "selling_price": "100", "gst_rate": "18", "stock_qty": "5"},
        follow_redirects=True,
    )
    client.post(
        "/customers/save",
        data={"name": "History Customer", "phone": "9876502222", "state_code": "27"},
        follow_redirects=True,
    )

    with app.app_context():
        product = Product.query.filter_by(sku="HIST-1").first()
        customer = Customer.query.filter_by(name="History Customer").first()

    response = client.post(
        "/api/billing/save",
        json={
            "action": "finalize",
            "customer_id": customer.id,
            "payment_method": "cash",
            "paid_amount": 0,
            "items": [{"product_id": product.id, "quantity": 1, "unit_price": 100, "gst_rate": 18}],
        },
    )
    assert response.status_code == 201

    delete = client.post(
        f"/customers/{customer.id}/delete",
        data={"confirmation": "DELETE"},
        follow_redirects=True,
    )
    assert delete.status_code == 200
    with app.app_context():
        assert db_get(Customer, customer.id) is not None
        assert db_get(Invoice, response.get_json()["invoice_id"]) is not None


def db_get(model, record_id):
    from extensions import db
    return db.session.get(model, record_id)
