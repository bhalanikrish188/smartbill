import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


INDIAN_STATES = [
    ("01", "Jammu & Kashmir"),
    ("02", "Himachal Pradesh"),
    ("03", "Punjab"),
    ("04", "Chandigarh"),
    ("05", "Uttarakhand"),
    ("06", "Haryana"),
    ("07", "Delhi"),
    ("08", "Rajasthan"),
    ("09", "Uttar Pradesh"),
    ("10", "Bihar"),
    ("11", "Sikkim"),
    ("12", "Arunachal Pradesh"),
    ("13", "Nagaland"),
    ("14", "Manipur"),
    ("15", "Mizoram"),
    ("16", "Tripura"),
    ("17", "Meghalaya"),
    ("18", "Assam"),
    ("19", "West Bengal"),
    ("20", "Jharkhand"),
    ("21", "Odisha"),
    ("22", "Chhattisgarh"),
    ("23", "Madhya Pradesh"),
    ("24", "Gujarat"),
    ("26", "Dadra & Nagar Haveli and Daman & Diu"),
    ("27", "Maharashtra"),
    ("29", "Karnataka"),
    ("30", "Goa"),
    ("31", "Lakshadweep"),
    ("32", "Kerala"),
    ("33", "Tamil Nadu"),
    ("34", "Puducherry"),
    ("35", "Andaman & Nicobar Islands"),
    ("36", "Telangana"),
    ("37", "Andhra Pradesh"),
    ("38", "Ladakh"),
]

STATE_CODE_TO_NAME = dict(INDIAN_STATES)
STATE_NAME_TO_CODE = {name.lower(): code for code, name in INDIAN_STATES}


def _resolve_database_uri() -> str:
    """Resolve primary MySQL URI with optional local SQLite fallback when MySQL is unavailable."""
    explicit_uri = os.getenv("DATABASE_URL", "").strip()
    use_fallback = os.getenv("USE_SQLITE_FALLBACK", "true").lower() == "true"
    sqlite_rel = os.getenv("SQLITE_PATH", "instance/smartbill_dev.db")
    sqlite_abs = (BASE_DIR / sqlite_rel).resolve()
    sqlite_abs.parent.mkdir(parents=True, exist_ok=True)
    sqlite_uri = f"sqlite:///{sqlite_abs}"

    if not explicit_uri:
        return sqlite_uri

    if explicit_uri.startswith("sqlite"):
        return explicit_uri

    if not use_fallback:
        return explicit_uri

    # Test MySQL reachability briefly; fall back to SQLite if MySQL daemon is offline
    if explicit_uri.startswith("mysql"):
        try:
            from sqlalchemy import create_engine, text

            eng = create_engine(explicit_uri, connect_args={"connect_timeout": 2})
            with eng.connect() as conn:
                conn.execute(text("SELECT 1"))
            eng.dispose()
            return explicit_uri
        except Exception:
            return sqlite_uri

    return explicit_uri


class Config:
    """Base application configuration."""

    SECRET_KEY = os.getenv("SECRET_KEY", "smartbill-dev-secret-change-in-production")
    WTF_CSRF_ENABLED = os.getenv("WTF_CSRF_ENABLED", "True").lower() == "true"

    SQLALCHEMY_DATABASE_URI = _resolve_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {"pool_pre_ping": True, "pool_recycle": 280}
        if SQLALCHEMY_DATABASE_URI.startswith("mysql")
        else {}
    )

    UPLOAD_FOLDER = str((BASE_DIR / os.getenv("UPLOAD_FOLDER", "uploads")).resolve())
    GENERATED_INVOICES_FOLDER = str(
        (BASE_DIR / os.getenv("GENERATED_INVOICES_FOLDER", "generated_invoices")).resolve()
    )
    MAX_CONTENT_LENGTH = int(os.getenv("MAX_CONTENT_LENGTH", 5 * 1024 * 1024))
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # Session security
    SESSION_COOKIE_HTTPONLY = os.getenv("SESSION_COOKIE_HTTPONLY", "True").lower() == "true"
    SESSION_COOKIE_SAMESITE = os.getenv("SESSION_COOKIE_SAMESITE", "Lax")
    SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", "False").lower() == "true"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)

    # SMTP Email settings
    MAIL_SERVER = os.getenv("MAIL_SERVER", "")
    MAIL_PORT = int(os.getenv("MAIL_PORT", 587))
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USE_SSL = os.getenv("MAIL_USE_SSL", "false").lower() == "true"
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER", "SmartBill <noreply@smartbill.local>")

    # WhatsApp Business Cloud API (Optional)
    WHATSAPP_API_ENABLED = os.getenv("WHATSAPP_API_ENABLED", "false").lower() == "true"
    WHATSAPP_API_VERSION = os.getenv("WHATSAPP_API_VERSION", "v21.0")
    WHATSAPP_PHONE_NUMBER_ID = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "")
    WHATSAPP_ACCESS_TOKEN = os.getenv("WHATSAPP_ACCESS_TOKEN", "")
    WHATSAPP_DEFAULT_COUNTRY_CODE = os.getenv("WHATSAPP_DEFAULT_COUNTRY_CODE", "91")


class TestingConfig(Config):
    """Isolated test configuration using in-memory/temp SQLite."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}
