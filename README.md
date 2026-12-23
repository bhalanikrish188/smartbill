# SmartBill – Multi-Shop Online Billing Management System

SmartBill is a multi-tenant SaaS POS & GST billing platform built with **Flask**, **SQLAlchemy**, **PostgreSQL/Supabase**, **Bootstrap 5**, **Chart.js**, and **ReportLab**.

Each registered shopkeeper receives an isolated workspace with role-based staff access (`Owner`, `Manager`, `Cashier`), inventory-linked billing, 3 downloadable PDF invoice templates, WhatsApp sharing, SMTP email delivery, and exportable GST/sales reports.

---

## Key Features

- **Multi-Tenant Security**: Strict `shop_id` isolation enforced server-side from `current_user.shop_id`. Cross-shop access returns `404`.
- **Cloud Authentication & RBAC**: Mobile OTP registration, mobile/email login, optional two-step login, server-side multi-device sessions, logout from all devices, Werkzeug password hashing, CSRF protection, and `Owner` / `Manager` / `Cashier` permissions.
- **Cloud Sync & Backup**: Server-side shop revision polling refreshes other logged-in devices, encrypted JSON backups run automatically once per day, and restore adds missing records without deleting existing data.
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
Edit `.env` and set a strong `SECRET_KEY`, PostgreSQL/Supabase database URL, Twilio SMS, backup encryption, SMTP, and optional WhatsApp Cloud API credentials.

> **Database Note:** SmartBill uses PostgreSQL/Supabase as its production database. `DATABASE_URL` may use `postgresql://`, `postgres://`, or `postgresql+psycopg://`; the app normalizes it to psycopg v3. SQLite remains available only for local development/testing.

### 3. PostgreSQL / Supabase Database Setup
Create a Supabase project, use the pooler connection URL, and apply the generated
schema and RLS policies:

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/schema_postgresql.sql
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/rls_postgresql.sql
```

See [migrations/POSTGRESQL_SETUP.md](migrations/POSTGRESQL_SETUP.md) for role
creation, RLS context, safe MySQL/SQLite migration, and backup/restore.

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

1. Set `APP_ENV=production`, `USE_SQLITE_FALLBACK=false`, `SESSION_COOKIE_SECURE=True`, and cryptographically random `SECRET_KEY` and `OTP_PEPPER`.
2. Point `DATABASE_URL` to your managed PostgreSQL/Supabase instance. Apply `migrations/schema_postgresql.sql` and `migrations/rls_postgresql.sql` for a new database.
3. Configure Twilio (`SMS_PROVIDER=twilio`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM_NUMBER`) for production OTP SMS.
4. Generate `BACKUP_ENCRYPTION_KEY` with `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"` and store it securely.
5. Configure SMTP credentials (`MAIL_SERVER`, `MAIL_PORT`, `MAIL_USERNAME`, `MAIL_PASSWORD`) for live invoice emails and password reset emails.
6. Optionally configure Meta WhatsApp Business Cloud API (`WHATSAPP_API_ENABLED=true`, `WHATSAPP_PHONE_NUMBER_ID`, `WHATSAPP_ACCESS_TOKEN`) for automated PDF document messages.
7. Serve behind Gunicorn + Nginx/HTTPS:
   ```bash
   pip install gunicorn
   gunicorn -w 4 -b 0.0.0.0:8000 "app:app"
   ```

The included `Dockerfile` and `Procfile` are production-ready entry points. The platform must provide the environment variables above and persistent storage for `UPLOAD_FOLDER`, `GENERATED_INVOICES_FOLDER`, and `BACKUP_FOLDER`, or use object storage in a future deployment.
