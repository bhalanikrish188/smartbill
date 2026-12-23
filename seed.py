from datetime import date, timedelta
from decimal import Decimal
from extensions import db
from models.billing import Invoice, InvoiceItem, Payment
from models.catalog import Category, Product
from models.customer import Customer
from models.shop import Shop, ShopSettings
from models.user import User
from services.invoice_calc import allocate_invoice_number, calculate_invoice_totals
from services.pdf_service import generate_invoice_pdf


def seed_demo_data():
    """Create two isolated sample shops with products, customers, staff, and sample invoices."""
    if Shop.query.first():
        return

    # Shop 1: Apex Electronics & Appliances (Maharashtra - 27)
    shop1 = Shop(
        name="Apex Electronics & Appliances",
        owner_name="Rajesh Sharma",
        business_type="Electronics & Retail",
        address="Shop 14, Tech Plaza, MG Road\nPune, Maharashtra - 411001",
        state="Maharashtra",
        state_code="27",
        phone="9822011223",
        email="billing@apexelectronics.in",
        gstin="27AABCA1234F1Z5",
    )
    db.session.add(shop1)
    db.session.flush()

    db.session.add(
        ShopSettings(
            shop_id=shop1.id,
            invoice_prefix="APX",
            next_invoice_seq=1,
            default_template="professional_gst",
            bank_name="HDFC Bank",
            account_number="50200019283746",
            ifsc_code="HDFC0000142",
            branch_name="MG Road Pune",
            upi_id="apexelectronics@hdfcbank",
            invoice_footer="Thank you for choosing Apex Electronics! 1-Year Brand Warranty applies.",
        )
    )

    owner1 = User(shop_id=shop1.id, full_name="Rajesh Sharma", email="rajesh@apexelectronics.in", phone="9822011223", role=User.ROLE_OWNER)
    owner1.mobile_verified = True
    owner1.set_password("Demo@1234")
    mgr1 = User(shop_id=shop1.id, full_name="Priya Nair", email="priya@apexelectronics.in", phone="9822011224", role=User.ROLE_MANAGER)
    mgr1.mobile_verified = True
    mgr1.set_password("Demo@1234")
    cash1 = User(shop_id=shop1.id, full_name="Amit Verma", email="amit@apexelectronics.in", phone="9822011225", role=User.ROLE_CASHIER)
    cash1.mobile_verified = True
    cash1.set_password("Demo@1234")
    db.session.add_all([owner1, mgr1, cash1])

    cat_elec = Category(shop_id=shop1.id, name="Smart Gadgets")
    cat_acc = Category(shop_id=shop1.id, name="Accessories")
    cat_app = Category(shop_id=shop1.id, name="Home Appliances")
    db.session.add_all([cat_elec, cat_acc, cat_app])
    db.session.flush()

    p1 = Product(shop_id=shop1.id, category_id=cat_elec.id, name="Wireless Noise-Canceling Headphones", sku="APX-HD101", barcode="8901001001", purchase_price=2400, selling_price=3499, gst_rate=18, stock_qty=28, unit="PCS")
    p2 = Product(shop_id=shop1.id, category_id=cat_acc.id, name="USB-C 65W GaN Fast Charger", sku="APX-CH065", barcode="8901001002", purchase_price=850, selling_price=1299, gst_rate=18, stock_qty=45, unit="PCS")
    p3 = Product(shop_id=shop1.id, category_id=cat_app.id, name="Smart Air Purifier Pro", sku="APX-AP200", barcode="8901001003", purchase_price=6800, selling_price=8990, gst_rate=18, stock_qty=12, unit="PCS")
    p4 = Product(shop_id=shop1.id, category_id=cat_acc.id, name="Mechanical RGB Keyboard", sku="APX-KB087", barcode="8901001004", purchase_price=1800, selling_price=2699, gst_rate=18, stock_qty=4, unit="PCS", low_stock_threshold=5)
    db.session.add_all([p1, p2, p3, p4])

    c1 = Customer(shop_id=shop1.id, name="Vikram Mehta", phone="9811223344", email="vikram.mehta@example.com", billing_address="204 Emerald Towers, Kothrud, Pune", state="Maharashtra", state_code="27", gstin="")
    c2 = Customer(shop_id=shop1.id, name="TechSpark Solutions Pvt Ltd", phone="9899887766", email="accounts@techspark.in", billing_address="5th Floor, Cyber Park, Ahmedabad", state="Gujarat", state_code="24", gstin="24AABCT9988K1Z2")
    db.session.add_all([c1, c2])
    db.session.flush()

    # Sample finalized invoices for Shop 1
    for days_ago, cust, items_spec, paid_ratio, method, supply in [
        (3, c1, [(p1, 2), (p2, 2)], Decimal("1"), Payment.METHOD_UPI, "intra_state"),
        (1, c2, [(p3, 1), (p4, 2)], Decimal("0.5"), Payment.METHOD_BANK, "inter_state"),
        (0, c1, [(p2, 3)], Decimal("1"), Payment.METHOD_CASH, "intra_state"),
    ]:
        raw_items = [
            {
                "product_id": prod.id,
                "product_name": prod.name,
                "sku": prod.sku,
                "unit": prod.unit,
                "quantity": qty,
                "unit_price": prod.selling_price,
                "discount_type": "flat",
                "discount_value": 0,
                "gst_rate": prod.gst_rate,
            }
            for prod, qty in items_spec
        ]
        calc = calculate_invoice_totals(raw_items, supply_type=supply, rounding_mode="nearest")
        inv_num = allocate_invoice_number(shop1.id)
        paid_amt = (calc.grand_total * paid_ratio).quantize(Decimal("0.01"))
        bal = calc.grand_total - paid_amt
        inv = Invoice(
            shop_id=shop1.id,
            customer_id=cust.id,
            created_by_user_id=owner1.id,
            invoice_number=inv_num,
            invoice_date=date.today() - timedelta(days=days_ago),
            status=Invoice.STATUS_FINALIZED,
            payment_status=Invoice.PAY_PAID if bal == 0 else Invoice.PAY_PARTIAL,
            template_name="professional_gst",
            supply_type=supply,
            subtotal=calc.subtotal,
            item_discount_total=calc.item_discount_total,
            bill_discount_amount=calc.bill_discount_amount,
            taxable_amount=calc.taxable_amount,
            cgst_amount=calc.cgst_amount,
            sgst_amount=calc.sgst_amount,
            igst_amount=calc.igst_amount,
            tax_total=calc.tax_total,
            round_off=calc.round_off,
            grand_total=calc.grand_total,
            paid_amount=paid_amt,
            balance_due=bal,
        )
        db.session.add(inv)
        db.session.flush()
        for ci in calc.items:
            db.session.add(InvoiceItem(
                shop_id=shop1.id, invoice_id=inv.id, product_id=ci.product_id,
                product_name_snapshot=ci.product_name, sku_snapshot=ci.sku, unit_snapshot=ci.unit,
                quantity=ci.quantity, unit_price=ci.unit_price, discount_type=ci.discount_type,
                discount_value=ci.discount_value, discount_amount=ci.discount_amount,
                taxable_value=ci.taxable_value, gst_rate=ci.gst_rate,
                cgst_amount=ci.cgst_amount, sgst_amount=ci.sgst_amount, igst_amount=ci.igst_amount,
                line_total=ci.line_total,
            ))
        if paid_amt > 0:
            db.session.add(Payment(
                shop_id=shop1.id, invoice_id=inv.id, customer_id=cust.id,
                recorded_by_user_id=owner1.id, amount=paid_amt, payment_method=method,
            ))
        if bal > 0:
            cust.outstanding_balance = Decimal(str(cust.outstanding_balance or 0)) + bal
        db.session.flush()
        generate_invoice_pdf(inv)

    # Shop 2: GreenMart Organics (Karnataka - 29) — proves strict multi-tenant isolation
    shop2 = Shop(
        name="GreenMart Organics",
        owner_name="Neha Kulkarni",
        business_type="Organic Grocery",
        address="22 Indiranagar 100ft Road\nBengaluru, Karnataka - 560038",
        state="Karnataka",
        state_code="29",
        phone="9900112233",
        email="hello@greenmart.in",
        gstin="29AABCG5678M1Z9",
    )
    db.session.add(shop2)
    db.session.flush()
    db.session.add(ShopSettings(shop_id=shop2.id, invoice_prefix="GM", default_template="modern_retail", upi_id="greenmart@okicici"))
    owner2 = User(shop_id=shop2.id, full_name="Neha Kulkarni", email="neha@greenmart.in", phone="9900112233", role=User.ROLE_OWNER)
    owner2.mobile_verified = True
    owner2.set_password("Demo@1234")
    cat2 = Category(shop_id=shop2.id, name="Organic Staples")
    db.session.add_all([owner2, cat2])
    db.session.flush()
    db.session.add(Product(shop_id=shop2.id, category_id=cat2.id, name="Cold-Pressed Coconut Oil 1L", sku="GM-OIL01", purchase_price=320, selling_price=480, gst_rate=5, stock_qty=40, unit="LTR"))
    db.session.add(Customer(shop_id=shop2.id, name="Arjun Rao", phone="9944556677", email="arjun@example.com", billing_address="Koramangala 4th Block, Bengaluru", state="Karnataka", state_code="29"))

    db.session.commit()
