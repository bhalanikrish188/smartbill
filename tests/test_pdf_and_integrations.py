from models.catalog import Product
from models.customer import Customer
from services import email_service
from tests.conftest import register_shop


def test_pdf_templates_and_whatsapp_email_honest_integrations(app, client, monkeypatch):
    register_shop(client, "PrintShop", "Owner", "print@shop.com", prefix="PRT")
    client.post(
        "/products/save",
        data={"name": "Laser Printer", "sku": "LP-1", "selling_price": "12000", "gst_rate": "18", "stock_qty": "5", "unit": "PCS"},
        follow_redirects=True,
    )
    client.post(
        "/customers/save",
        data={"name": "Meera Nair", "phone": "9812345678", "email": "meera@example.com"},
        follow_redirects=True,
    )

    with app.app_context():
        pid = Product.query.filter_by(sku="LP-1").first().id
        cid = Customer.query.filter_by(name="Meera Nair").first().id

    inv_res = client.post(
        "/api/billing/save",
        json={
            "action": "finalize",
            "customer_id": cid,
            "payment_method": "card",
            "paid_amount": 14160,
            "items": [{"product_id": pid, "quantity": 1, "unit_price": 12000, "gst_rate": 18}],
        },
    )
    inv_id = inv_res.get_json()["invoice_id"]

    # All 3 PDF templates must produce valid PDF bytes
    for tpl in ("simple", "professional_gst", "modern_retail"):
        pdf_resp = client.get(f"/invoices/{inv_id}/pdf?template={tpl}")
        assert pdf_resp.status_code == 200
        assert pdf_resp.mimetype == "application/pdf"
        assert pdf_resp.data[:5] == b"%PDF-"

    # Print preview renders cleanly
    prev = client.get(f"/invoices/{inv_id}/print?template=modern_retail")
    assert prev.status_code == 200
    assert b"RETAIL TAX INVOICE" in prev.data

    # WhatsApp detail page contains wa.me URL & honest Cloud API check
    detail = client.get(f"/invoices/{inv_id}")
    assert b"https://wa.me/919812345678" in detail.data

    wa_cloud = client.post(f"/invoices/{inv_id}/whatsapp-cloud", json={"phone": "9812345678"})
    assert wa_cloud.status_code == 400
    assert wa_cloud.get_json()["success"] is False

    # Unconfigured SMTP must report failure honestly
    mail_fail = client.post(f"/invoices/{inv_id}/send-email", json={"email": "meera@example.com"})
    assert mail_fail.status_code == 400
    assert mail_fail.get_json()["success"] is False

    # Configured SMTP mock verifies PDF attachment is sent
    sent_messages = []

    class DummySMTP:
        def __init__(self, *args, **kwargs):
            pass
        def __enter__(self):
            return self
        def __exit__(self, *args):
            pass
        def starttls(self):
            pass
        def login(self, u, p):
            pass
        def send_message(self, msg):
            sent_messages.append(msg)

    app.config["MAIL_SERVER"] = "smtp.example.com"
    app.config["MAIL_USERNAME"] = "bot@example.com"
    app.config["MAIL_PASSWORD"] = "secret"
    monkeypatch.setattr(email_service.smtplib, "SMTP", DummySMTP)

    mail_ok = client.post(f"/invoices/{inv_id}/send-email", json={"email": "meera@example.com"})
    assert mail_ok.status_code == 200
    assert mail_ok.get_json()["success"] is True
    assert len(sent_messages) == 1
    attachments = list(sent_messages[0].iter_attachments())
    assert len(attachments) == 1
    assert attachments[0].get_filename() == "PRT-00001.pdf"


def test_local_upi_qr_generation(app, client):
    register_shop(client, "UPI Shop", "UPI Owner", "upi@shop.com")
    with app.app_context():
        from extensions import db
        from models.shop import Shop
        from models.user import User
        shop = db.session.get(
            Shop, User.query.filter_by(email="upi@shop.com").first().shop_id
        )
        shop.settings.upi_id = "upiowner@okaxis"
        db.session.commit()

    page = client.get("/settings/upi-qr")
    assert page.status_code == 200
    assert b"UPI Payment QR" in page.data

    qr = client.get("/settings/upi-qr/image?amount=125.50&note=Test%20payment")
    assert qr.status_code == 200
    assert qr.mimetype == "image/png"
    assert qr.data.startswith(b"\x89PNG")
