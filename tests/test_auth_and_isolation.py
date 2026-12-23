from datetime import timedelta
from extensions import db
from models.catalog import Product
from models.customer import Customer
from models.shop import IntegrationState, Shop, utcnow
from models.user import (
    EmailVerificationToken,
    OtpChallenge,
    PasswordResetToken,
    User,
    UserSession,
)
from services.backup_service import create_backup_file, decrypt_backup, restore_shop_payload
from services.sms_service import hash_otp
from tests.conftest import login_user_client, register_shop


def test_registration_login_and_password_reset(app, client):
    assert client.get("/register").status_code == 200
    resp = register_shop(client, "Alpha Store", "Alice", "alice@alpha.com")
    assert resp.status_code == 200
    assert b"Alpha Store" in resp.data

    with app.app_context():
        assert Shop.query.count() == 1
        user = User.query.filter_by(email="alice@alpha.com").first()
        assert user is not None
        assert user.role == User.ROLE_OWNER

    client.post("/logout", follow_redirects=True)
    resp = login_user_client(client, "alice@alpha.com", "Password123!")
    assert b"Alpha Store" in resp.data

    client.post("/logout", follow_redirects=True)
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


def test_email_verification_token(app, client):
    register_shop(client, "Email Store", "Email Owner", "verify@store.com")
    with app.app_context():
        user = User.query.filter_by(email="verify@store.com").first()
        token = EmailVerificationToken.query.filter_by(user_id=user.id).first()
        assert token is not None
        assert user.email_verified is False
        token_value = token.token

    response = client.get(f"/verify-email/{token_value}", follow_redirects=True)
    assert response.status_code == 200
    with app.app_context():
        user = User.query.filter_by(email="verify@store.com").first()
        assert user.email_verified is True
        assert user.email_verified_at is not None


def test_post_only_logout_and_pwa_assets(app, client):
    register_shop(client, "PWA Store", "PWA Owner", "pwa@store.com")
    assert client.get("/logout").status_code == 405
    assert client.get("/sw.js").status_code == 200
    assert client.get("/static/manifest.webmanifest").status_code == 200
    assert client.get("/static/icons/icon-192.png").status_code == 200
    assert client.get("/static/icons/icon-512.png").status_code == 200


def test_registration_otp_validation_resend_and_expiry(app, client):
    phone = "9876543210"
    resp = client.post(
        "/register",
        data={
            "shop_name": "OTP Shop",
            "owner_name": "OTP Owner",
            "business_type": "Retail Store",
            "phone": phone,
            "email": "",
            "state_code": "27",
            "gstin": "",
            "invoice_prefix": "OTP",
            "address": "Test address",
            "password": "Password123!",
            "confirm_password": "Password123!",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 200
    assert b"Enter your 6-digit OTP" in resp.data

    resp = client.post("/verify-otp", data={"otp": "000000"}, follow_redirects=False)
    assert resp.status_code == 400
    assert b"Invalid OTP" in resp.data

    with app.app_context():
        challenge = OtpChallenge.query.filter_by(
            mobile=phone, purpose=OtpChallenge.PURPOSE_REGISTER
        ).first()
        assert challenge is not None
        assert challenge.otp_hash != "000000"
        assert challenge.attempts == 1
        challenge.resend_available_at = utcnow() - timedelta(seconds=1)
        challenge.send_count = 0
        db.session.commit()

    resp = client.post("/resend-otp", follow_redirects=False)
    assert resp.status_code == 200
    assert b"OTP Sent Successfully" in resp.data

    with app.app_context():
        challenge = OtpChallenge.query.filter_by(
            mobile=phone, purpose=OtpChallenge.PURPOSE_REGISTER
        ).first()
        challenge.expires_at = utcnow() - timedelta(seconds=1)
        db.session.commit()
    resp = client.post("/verify-otp", data={"otp": "123456"}, follow_redirects=False)
    assert resp.status_code == 400
    assert b"OTP Expired" in resp.data

    with app.app_context():
        challenge = OtpChallenge.query.filter_by(
            mobile=phone, purpose=OtpChallenge.PURPOSE_REGISTER
        ).first()
        challenge.expires_at = utcnow() + timedelta(minutes=5)
        challenge.otp_hash = hash_otp("123456")
        challenge.attempts = 0
        challenge.consumed_at = None
        db.session.commit()
    resp = client.post("/verify-otp", data={"otp": "123456"}, follow_redirects=True)
    assert b"Account Created Successfully" in resp.data

    with app.app_context():
        assert User.query.filter_by(phone=phone).first().mobile_verified


def test_multi_device_session_management(app, client):
    register_shop(client, "Device Shop", "Device Owner", "device@shop.com")
    other_client = app.test_client()
    login_user_client(other_client, "device@shop.com")

    with app.app_context():
        user = User.query.filter_by(email="device@shop.com").first()
        sessions = UserSession.query.filter_by(user_id=user.id).all()
        assert len(sessions) == 2
        with client.session_transaction() as browser_session:
            session_id = browser_session["_smartbill_session_id"]
        current_id = UserSession.query.filter_by(session_id=session_id).first().id

    assert client.get("/dashboard").status_code == 200
    assert other_client.get("/dashboard").status_code == 200
    resp = other_client.post(
        f"/account/devices/{current_id}/revoke",
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert client.get("/dashboard", follow_redirects=False).status_code == 302

    other_client.post("/account/devices/logout-all", follow_redirects=True)
    assert other_client.get("/dashboard", follow_redirects=False).status_code == 302


def test_sync_revision_and_encrypted_backup_restore(app, client):
    register_shop(client, "Cloud Shop", "Cloud Owner", "cloud@shop.com")
    client.post(
        "/products/save",
        data={
            "name": "Cloud Product",
            "sku": "CLOUD-1",
            "selling_price": "500",
            "gst_rate": "18",
            "stock_qty": "10",
            "unit": "PCS",
        },
        follow_redirects=True,
    )
    status = client.get("/api/sync/status")
    assert status.status_code == 200
    assert status.get_json()["revision"] > 0

    with app.app_context():
        shop_id = User.query.filter_by(email="cloud@shop.com").first().shop_id
        product = Product.query.filter_by(shop_id=shop_id, sku="CLOUD-1").first()
        product_id = product.id
        path, payload = create_backup_file(shop_id)
        assert decrypt_backup(path.read_bytes()) == payload
        db.session.delete(product)
        db.session.commit()
        assert Product.query.filter_by(id=product_id).first() is None
        assert restore_shop_payload(payload, shop_id) >= 1
        assert Product.query.filter_by(id=product_id).first() is not None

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
    assert c_cash.get("/settings/api-integrations", follow_redirects=False).status_code == 302
    assert c_cash.get("/account/backup/download", follow_redirects=False).status_code == 302
    assert c_cash.post("/account/backup/restore", follow_redirects=False).status_code == 302
    assert c_cash.post("/products/save", data={"name": "Blocked", "sku": "BLK"}, follow_redirects=False).status_code == 302


def test_api_integration_dashboard_and_honest_status(app, client):
    register_shop(client, "Integration Shop", "Owner", "integration@shop.com")
    dashboard = client.get("/settings/api-integrations")
    assert dashboard.status_code == 200
    assert b"API & Integration Settings" in dashboard.data
    assert b"Supabase PostgreSQL" in dashboard.data
    assert b"Razorpay" in dashboard.data

    app.config["MAIL_USERNAME"] = "owner@example.com"
    app.config["MAIL_PASSWORD"] = "super-secret-password"
    dashboard = client.get("/settings/api-integrations")
    assert b"super-secret-password" not in dashboard.data

    test_database = client.post(
        "/settings/api-integrations/database/test",
        follow_redirects=True,
    )
    assert test_database.status_code == 200
    with app.app_context():
        state = IntegrationState.query.filter_by(
            shop_id=User.query.filter_by(email="integration@shop.com").first().shop_id,
            service_key="database",
        ).first()
        assert state is not None
        assert state.status == "connection_failed"

    disconnect = client.post(
        "/settings/api-integrations/database/disconnect",
        follow_redirects=True,
    )
    assert disconnect.status_code == 200
    with app.app_context():
        state = IntegrationState.query.filter_by(
            shop_id=User.query.filter_by(email="integration@shop.com").first().shop_id,
            service_key="database",
        ).first()
        assert state.enabled is False
