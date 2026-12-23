import sys
from pathlib import Path
import pytest

SMARTBILL_ROOT = Path(__file__).resolve().parent.parent
if str(SMARTBILL_ROOT) not in sys.path:
    sys.path.insert(0, str(SMARTBILL_ROOT))

from app import create_app
from config import TestingConfig
from extensions import db


@pytest.fixture()
def app(tmp_path):
    class LocalTestConfig(TestingConfig):
        UPLOAD_FOLDER = str(tmp_path / "uploads")
        GENERATED_INVOICES_FOLDER = str(tmp_path / "generated_invoices")
        BACKUP_FOLDER = str(tmp_path / "backups")

    test_app = create_app(LocalTestConfig)
    with test_app.app_context():
        db.create_all()

    yield test_app

    with test_app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def register_shop(client, shop_name, owner_name, email, password="Password123!", state_code="27", prefix="INV", phone=None):
    phone = phone or f"9{id(client) % 10**9:09d}"
    response = client.post(
        "/register",
        data={
            "shop_name": shop_name,
            "owner_name": owner_name,
            "business_type": "Retail Store",
            "phone": phone,
            "email": email,
            "state_code": state_code,
            "gstin": "27AABCU9603R1ZM",
            "invoice_prefix": prefix,
            "address": "123 Market Road",
            "password": password,
            "confirm_password": password,
        },
        follow_redirects=False,
    )
    if response.status_code == 200:
        return client.post(
            "/verify-otp",
            data={"otp": "123456"},
            follow_redirects=True,
        )
    return response


def login_user_client(client, email, password="Password123!"):
    return client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=True,
    )
