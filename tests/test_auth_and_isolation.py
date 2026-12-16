from models.catalog import Product
from models.customer import Customer
from models.shop import Shop
from models.user import PasswordResetToken, User
from tests.conftest import login_user_client, register_shop


def test_registration_login_and_password_reset(app, client):
    resp = register_shop(client, "Alpha Store", "Alice", "alice@alpha.com")
    assert resp.status_code == 200
    assert b"Alpha Store" in resp.data

    with app.app_context():
        assert Shop.query.count() == 1
        user = User.query.filter_by(email="alice@alpha.com").first()
        assert user is not None
        assert user.role == User.ROLE_OWNER

    # Logout & login
    client.get("/logout", follow_redirects=True)
    resp = login_user_client(client, "alice@alpha.com", "Password123!")
    assert b"Alpha Store" in resp.data

    # Password reset flow
    client.get("/logout", follow_redirects=True)
    resp = client.post("/forgot-password", data={"email": "alice@alpha.com"}, follow_redirects=True)
    assert resp.status_code == 200
    with app.app_context():
        prt = PasswordResetToken.query.first()
        assert prt is not None and prt.is_valid
        tok = prt.token

    resp = client.post(
        f"/reset-password/{tok}",
        data={"password": "NewPassword99!", "confirm_password": "NewPassword99!"},
        follow_redirects=True,
    )
    assert b"Your password has been updated" in resp.data

    resp = login_user_client(client, "alice@alpha.com", "NewPassword99!")
    assert b"Alpha Store" in resp.data


def test_multi_tenant_isolation_and_employee_rbac(app):
    c1 = app.test_client()
    c2 = app.test_client()

    register_shop(c1, "Shop One", "Owner One", "owner1@shop1.com", prefix="ONE")
    register_shop(c2, "Shop Two", "Owner Two", "owner2@shop2.com", prefix="TWO")

    # Shop 1 creates a product, customer, and cashier employee
    c1.post(
        "/products/save",
        data={"name": "Secret Item 1", "sku": "S1-001", "selling_price": "500", "gst_rate": "18", "stock_qty": "20", "unit": "PCS"},
        follow_redirects=True,
    )
    c1.post(
        "/customers/save",
        data={"name": "Shop1 VIP", "phone": "9000000001", "state_code": "27"},
        follow_redirects=True,
    )
    c1.post(
        "/settings/employees/save",
        data={"full_name": "Cashier Bob", "email": "bob@shop1.com", "phone": "9000000002", "role": "cashier", "password": "Cashier123!"},
        follow_redirects=True,
    )

    with app.app_context():
        p1 = Product.query.filter_by(sku="S1-001").first()
        cust1 = Customer.query.filter_by(name="Shop1 VIP").first()
        assert p1 is not None and cust1 is not None
        p1_id, cust1_id = p1.id, cust1.id

    # Shop 2 MUST NOT see or access Shop 1's records
    assert c2.get(f"/customers/{cust1_id}").status_code == 404
    assert c2.post(f"/products/{p1_id}/delete").status_code == 404
    res_search = c2.get("/api/products/search?q=Secret")
    assert res_search.get_json()["products"] == []

    # Cashier RBAC checks
    c_cash = app.test_client()
    login_user_client(c_cash, "bob@shop1.com", "Cashier123!")
    assert c_cash.get("/billing/new").status_code == 200
    assert c_cash.get("/reports", follow_redirects=False).status_code == 302
    assert c_cash.get("/settings/shop", follow_redirects=False).status_code == 302
    assert c_cash.get("/settings/employees", follow_redirects=False).status_code == 302
    assert c_cash.post("/products/save", data={"name": "Blocked", "sku": "BLK"}, follow_redirects=False).status_code == 302
