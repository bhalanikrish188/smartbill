import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from flask import current_app
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy.exc import IntegrityError
from extensions import db
from models.billing import Invoice, InvoiceItem, Payment
from models.catalog import (
    Category,
    Product,
    ProductExpiryRecord,
    ProductPriceHistory,
    StockTransaction,
)
from models.customer import Customer
from models.karigar import Karigar, KarigarSalary, KarigarTransaction
from models.ledger import CustomerLedger, CustomerLedgerStatement
from models.offers import CouponOffer, CouponUsage
from models.purchases import (
    PurchaseInvoice,
    PurchaseItem,
    Supplier,
    SupplierLedger,
    SupplierPayment,
)
from models.expenses import (
    BankTransaction,
    CashbookTransaction,
    CashRegister,
    Expense,
    ExpenseCategory,
)
from models.returns import ReturnExchange, ReturnExchangeItem
from models.shop import (
    AuditLog,
    BackupSnapshot,
    IntegrationState,
    Shop,
    ShopSettings,
    ShopSyncState,
    utcnow,
)
from models.staff import (
    StaffAttendance,
    StaffEmployee,
    StaffHoliday,
    StaffLeaveRequest,
    StaffSalaryPayment,
)
from models.user import User
from models.warranty import Warranty, WarrantyRenewal, WarrantyService


BACKUP_MODELS = (
    ShopSettings,
    User,
    Category,
    Product,
    Customer,
    Invoice,
    InvoiceItem,
    Payment,
    Karigar,
    KarigarTransaction,
    KarigarSalary,
    Warranty,
    WarrantyRenewal,
    WarrantyService,
    ReturnExchange,
    ReturnExchangeItem,
    StaffEmployee,
    StaffAttendance,
    StaffHoliday,
    StaffLeaveRequest,
    StaffSalaryPayment,
    CustomerLedger,
    CustomerLedgerStatement,
    CouponOffer,
    CouponUsage,
    Supplier,
    PurchaseInvoice,
    PurchaseItem,
    SupplierPayment,
    SupplierLedger,
    ExpenseCategory,
    Expense,
    CashRegister,
    CashbookTransaction,
    BankTransaction,
    StockTransaction,
    ProductPriceHistory,
    ProductExpiryRecord,
    IntegrationState,
    AuditLog,
)


def _serialize(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return str(value)
    return value


def create_backup_payload(shop_id: int) -> dict:
    shop = db.session.get(Shop, shop_id)
    if not shop:
        raise ValueError("Shop was not found.")
    tables = {"shops": [dict((column.name, _serialize(getattr(shop, column.name))) for column in Shop.__table__.columns)]}
    for model in BACKUP_MODELS:
        rows = model.query.filter_by(shop_id=shop_id).all()
        tables[model.__tablename__] = [
            dict((column.name, _serialize(getattr(row, column.name))) for column in model.__table__.columns)
            for row in rows
        ]
    state = ShopSyncState.query.filter_by(shop_id=shop_id).first()
    return {
        "format": "smartbill-shop-backup",
        "version": 1,
        "shop_id": shop_id,
        "revision": state.revision if state else 0,
        "created_at": utcnow().isoformat(),
        "tables": tables,
    }


def create_backup_file(shop_id: int) -> tuple[Path, dict]:
    payload = create_backup_payload(shop_id)
    folder = Path(current_app.config["BACKUP_FOLDER"])
    folder.mkdir(parents=True, exist_ok=True)
    key = current_app.config.get("BACKUP_ENCRYPTION_KEY", "")
    if not key:
        raise RuntimeError("BACKUP_ENCRYPTION_KEY is not configured.")
    filename = f"smartbill-shop-{shop_id}-{utcnow().strftime('%Y%m%dT%H%M%S%fZ')}.json.enc"
    path = folder / filename
    plaintext = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
    path.write_bytes(Fernet(key.encode("utf-8")).encrypt(plaintext))
    return path, payload


def decrypt_backup(data: bytes) -> dict:
    key = current_app.config.get("BACKUP_ENCRYPTION_KEY", "")
    if not key:
        raise RuntimeError("BACKUP_ENCRYPTION_KEY is not configured.")
    try:
        plaintext = Fernet(key.encode("utf-8")).decrypt(data)
        return json.loads(plaintext.decode("utf-8"))
    except (InvalidToken, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Backup file is invalid or encrypted with a different key.") from exc


def _deserialize(value, column):
    if value is None:
        return None
    python_type = column.type.python_type
    if python_type is datetime:
        return datetime.fromisoformat(value)
    if python_type is date:
        return date.fromisoformat(value)
    if python_type is Decimal:
        return Decimal(value)
    return value


def restore_shop_payload(payload: dict, shop_id: int) -> int:
    if payload.get("format") != "smartbill-shop-backup" or payload.get("version") != 1:
        raise ValueError("Unsupported backup format.")
    if int(payload.get("shop_id", 0)) != shop_id:
        raise ValueError("Backup belongs to a different shop.")

    model_by_table = {model.__tablename__: model for model in BACKUP_MODELS}
    model_by_table["shops"] = Shop
    restored = 0
    for table_name, rows in payload.get("tables", {}).items():
        model = model_by_table.get(table_name)
        if not model:
            continue
        for row in rows:
            values = {
                column.name: _deserialize(row.get(column.name), column)
                for column in model.__table__.columns
                if column.name in row
            }
            if model is not Shop and values.get("shop_id") != shop_id:
                continue
            try:
                with db.session.begin_nested():
                    db.session.execute(model.__table__.insert().values(**values))
                restored += 1
            except IntegrityError:
                continue
    db.session.commit()
    return restored


def ensure_daily_backup(shop_id: int) -> BackupSnapshot | None:
    latest = (
        BackupSnapshot.query.filter_by(shop_id=shop_id)
        .order_by(BackupSnapshot.created_at.desc())
        .first()
    )
    if latest and (utcnow() - latest.created_at).total_seconds() < 24 * 60 * 60:
        return latest
    path, payload = create_backup_file(shop_id)
    snapshot = BackupSnapshot(
        shop_id=shop_id,
        file_path=str(path),
        revision=payload["revision"],
        size_bytes=path.stat().st_size,
    )
    db.session.add(snapshot)
    db.session.commit()
    return snapshot
