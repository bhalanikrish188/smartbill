from decimal import Decimal

from models.catalog import Product, StockTransaction
from models.expenses import (
    BankTransaction,
    CashbookTransaction,
    CashRegister,
    Expense,
)
from models.purchases import PurchaseInvoice, Supplier, SupplierLedger
from tests.conftest import register_shop


def test_purchase_supplier_and_expense_database_operations(app, client):
    register_shop(client, "SQL Shop", "Owner", "sql@shop.com", prefix="SQL")
    client.post(
        "/products/save",
        data={
            "name": "SQL Product",
            "sku": "SQL-1",
            "selling_price": "300",
            "purchase_price": "150",
            "gst_rate": "18",
            "stock_qty": "5",
        },
        follow_redirects=True,
    )

    supplier_response = client.post(
        "/api/purchases/suppliers",
        json={
            "name": "SQL Supplier",
            "phone": "9876543210",
            "email": "supplier@example.com",
            "gstin": "27AABCU9603R1ZM",
        },
    )
    assert supplier_response.status_code == 201

    with app.app_context():
        supplier = Supplier.query.filter_by(name="SQL Supplier").first()
        product = Product.query.filter_by(sku="SQL-1").first()
        supplier_id = supplier.id
        product_id = product.id

    purchase_response = client.post(
        "/api/purchases/invoices",
        json={
            "supplier_id": supplier_id,
            "paid_amount": 500,
            "payment_method": "bank_transfer",
            "items": [
                {
                    "product_id": product_id,
                    "quantity": 10,
                    "unit_price": 150,
                    "gst_rate": 18,
                }
            ],
        },
    )
    assert purchase_response.status_code == 201
    purchase_id = purchase_response.get_json()["purchase_id"]

    with app.app_context():
        purchase = db_get(PurchaseInvoice, purchase_id)
        product = db_get(Product, product_id)
        supplier = db_get(Supplier, supplier_id)
        assert purchase.grand_total == Decimal("1770.00")
        assert purchase.balance_due == Decimal("1270.00")
        assert product.stock_qty == Decimal("15.000")
        assert supplier.outstanding_balance == Decimal("1270.00")
        assert StockTransaction.query.filter_by(
            shop_id=supplier.shop_id, reference_type="purchase_invoice"
        ).count() == 1
        assert SupplierLedger.query.filter_by(
            shop_id=supplier.shop_id, purchase_invoice_id=purchase.id
        ).count() == 2

    payment_response = client.post(
        f"/api/purchases/invoices/{purchase_id}/payment",
        json={"amount": 1270, "payment_method": "bank_transfer"},
    )
    assert payment_response.status_code == 200

    category_response = client.post(
        "/api/expenses/categories",
        json={"name": "Rent", "description": "Shop rent"},
    )
    assert category_response.status_code == 201
    category_id = category_response.get_json()["category_id"]

    expense_response = client.post(
        "/api/expenses",
        json={
            "category_id": category_id,
            "amount": 10000,
            "tax_amount": 1800,
            "payment_method": "bank_transfer",
            "vendor_name": "Landlord",
            "description": "Monthly shop rent",
        },
    )
    assert expense_response.status_code == 201

    cashbook_response = client.post(
        "/api/expenses/cashbook",
        json={"transaction_type": "income", "amount": 100, "description": "Counter receipt"},
    )
    assert cashbook_response.status_code == 201

    bank_response = client.post(
        "/api/expenses/bank",
        json={
            "transaction_type": "deposit",
            "amount": 1000,
            "bank_name": "Test Bank",
            "account_last4": "1234",
        },
    )
    assert bank_response.status_code == 201

    register_response = client.post(
        "/api/expenses/register",
        json={"opening_cash": 1000, "closing_cash": 1100, "expected_cash": 1100},
    )
    assert register_response.status_code == 201

    with app.app_context():
        expense = Expense.query.first()
        assert expense.amount == Decimal("10000.00")
        assert expense.tax_amount == Decimal("1800.00")
        assert CashbookTransaction.query.filter_by(expense_id=expense.id).count() == 1
        assert BankTransaction.query.count() == 1
        assert CashRegister.query.count() == 1


def db_get(model, record_id):
    from extensions import db
    return db.session.get(model, record_id)
