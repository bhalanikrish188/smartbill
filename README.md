# SmartBill – Multi-Shop Online Billing Management System

SmartBill is a multi-tenant SaaS POS & GST billing platform built with **Flask**, **SQLAlchemy**, **MySQL**, **Bootstrap 5**, **Chart.js**, and **ReportLab**.

Each registered shopkeeper receives an isolated workspace with role-based staff access (`Owner`, `Manager`, `Cashier`), inventory-linked billing, 3 downloadable PDF invoice templates, WhatsApp sharing, SMTP email delivery, and exportable GST/sales reports.

---

## Key Features

- **Multi-Tenant Security**: Strict `shop_id` isolation enforced server-side from `current_user.shop_id`. Cross-shop access returns `404`.
- **Authentication & RBAC**: Shop owner registration, owner & employee login, password reset tokens, Werkzeug password hashing, CSRF protection, and `Owner` / `Manager` / `Cashier` permissions.
- **Shop Profile & Branding**: Configure GSTIN, state code, address, invoice prefix, default PDF template, bank & UPI details, logo, and authorized signature.
- **Inventory & Customers**: Product/Category CRUD, SKU & barcode search, stock auto-deduction on invoice finalization, customer ledger & purchase history.
- **Advanced POS / Billing**: Inline quantity/price/item-discount/GST editing, bill-level discounts, automatic CGST+SGST (intra-state) vs IGST (inter-state), rounding, draft saving, and immutable finalized invoices with Credit Note cancellation.
- **3 PDF Invoice Templates**: `Simple Invoice`, `Professional GST Invoice`, and `Modern Retail Invoice` with ReportLab PDF download and print preview.
- **WhatsApp & Email Integrations**:
  - `wa.me` pre-filled invoice sharing + Web Share API PDF file sharing + optional WhatsApp Business Cloud API adapter.
  - Backend SMTP PDF attachment delivery (credentials via `.env`).
- **Reports & Analytics**: Daily/Weekly/Monthly/Yearly sales, GST slab summary, Product/Customer/Payment/Employee reports with Chart.js graphs and CSV export.

---

## Local Setup (macOS)

### 1. Create Virtual Environment & Install Dependencies
```bash
cd smartbill
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment Variables
```bash
cp .env.example .env
```
Edit `.env` and set a strong `SECRET_KEY` along with your MySQL, SMTP, and optional WhatsApp Cloud API credentials.

> **Database Note:** SmartBill uses MySQL (`mysql+pymysql://...`) as its primary database. If MySQL is not running locally and `USE_SQLITE_FALLBACK=true` is set in `.env`, SmartBill automatically falls back to a local SQLite database at `instance/smartbill_dev.db` for rapid development/testing. Set `USE_SQLITE_FALLBACK=false` in production.

### 3. MySQL Database Setup (macOS Homebrew)
```bash
brew install mysql
brew services start mysql
mysql -u root -p
```
Inside the MySQL shell:
```sql
CREATE DATABASE smartbill_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'smartbill_user'@'localhost' IDENTIFIED BY 'smartbill_pass';
GRANT ALL PRIVILEGES ON smartbill_db.* TO 'smartbill_user'@'localhost';
FLUSH PRIVILEGES;
```
Apply the schema migration:
```bash
mysql -u smartbill_user -p smartbill_db < migrations/schema_mysql.sql
```

### 4. Seed Demo Data (Optional – Development Only)
```bash
.venv/bin/flask --app app seed
```
Demo login credentials created by `seed.py`:
- **Shop 1 Owner**: `rajesh@apexelectronics.in` / `Demo@1234`
- **Shop 1 Manager**: `priya@apexelectronics.in` / `Demo@1234`
- **Shop 1 Cashier**: `amit@apexelectronics.in` / `Demo@1234`
- **Shop 2 Owner** (isolated tenant): `neha@greenmart.in` / `Demo@1234`

### 5. Run the Application
```bash
.venv/bin/python app.py
```
Open `http://127.0.0.1:5050` in your browser.

---

## Running Automated Tests
```bash
.venv/bin/pytest -v
```

---

## Production Deployment Checklist

1. Set `FLASK_ENV=production`, `USE_SQLITE_FALLBACK=false`, `SESSION_COOKIE_SECURE=True`, and a cryptographically random `SECRET_KEY`.
2. Point `DATABASE_URL` to your managed MySQL 8.0+ instance and run `migrations/schema_mysql.sql`.
3. Configure SMTP credentials (`MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`) for live invoice emails and password reset emails.
4. Optionally configure Meta WhatsApp Business Cloud API (`WHATSAPP_API_ENABLED=true`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`) for automated PDF document messages.
5. Serve behind Gunicorn + Nginx/HTTPS:
   ```bash
   pip install gunicorn
   gunicorn -w 4 -b 0.0.0.0:8000 "app:app"
   ```
