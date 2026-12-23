-- SmartBill Multi-Shop Online Billing Management System
-- MySQL 8.0+ Production Schema (UTF8MB4 / InnoDB)

CREATE DATABASE IF NOT EXISTS smartbill_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE smartbill_db;

CREATE TABLE IF NOT EXISTS shops (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(160) NOT NULL,
    owner_name VARCHAR(120) NOT NULL,
    business_type VARCHAR(80) NOT NULL DEFAULT 'Retail Store',
    address TEXT NOT NULL,
    state VARCHAR(80) NOT NULL DEFAULT 'Maharashtra',
    state_code VARCHAR(4) NOT NULL DEFAULT '27',
    phone VARCHAR(20) NOT NULL,
    email VARCHAR(150) NULL,
    gstin VARCHAR(20) NOT NULL DEFAULT '',
    pan VARCHAR(20) NOT NULL DEFAULT '',
    registration_number VARCHAR(100) NOT NULL DEFAULT '',
    logo_path VARCHAR(255) NOT NULL DEFAULT '',
    stamp_path VARCHAR(255) NOT NULL DEFAULT '',
    signature_path VARCHAR(255) NOT NULL DEFAULT '',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    mobile_verified TINYINT(1) NOT NULL DEFAULT 1,
    mobile_verified_at DATETIME NULL,
    two_factor_enabled TINYINT(1) NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX ix_shops_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS shop_settings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shop_id INT NOT NULL UNIQUE,
    invoice_prefix VARCHAR(20) NOT NULL DEFAULT 'INV',
    next_invoice_seq INT NOT NULL DEFAULT 1,
    next_credit_note_seq INT NOT NULL DEFAULT 1,
    default_template VARCHAR(32) NOT NULL DEFAULT 'professional_gst',
    bank_name VARCHAR(120) NOT NULL DEFAULT '',
    account_holder_name VARCHAR(120) NOT NULL DEFAULT '',
    account_number VARCHAR(60) NOT NULL DEFAULT '',
    ifsc_code VARCHAR(20) NOT NULL DEFAULT '',
    account_type VARCHAR(40) NOT NULL DEFAULT '',
    branch_name VARCHAR(120) NOT NULL DEFAULT '',
    upi_id VARCHAR(100) NOT NULL DEFAULT '',
    brand_color VARCHAR(7) NOT NULL DEFAULT '#1E7A45',
    invoice_heading VARCHAR(40) NOT NULL DEFAULT 'INVOICE',
    payment_terms TEXT NOT NULL,
    return_policy TEXT NOT NULL,
    show_gstin TINYINT(1) NOT NULL DEFAULT 1,
    show_pan TINYINT(1) NOT NULL DEFAULT 1,
    show_bank_details TINYINT(1) NOT NULL DEFAULT 1,
    show_upi_qr TINYINT(1) NOT NULL DEFAULT 1,
    invoice_footer TEXT NOT NULL,
    terms_conditions TEXT NOT NULL,
    rounding_mode VARCHAR(20) NOT NULL DEFAULT 'nearest',
    enable_igst_auto TINYINT(1) NOT NULL DEFAULT 1,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_shop_settings_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shop_id INT NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(150) NULL,
    phone VARCHAR(20) NOT NULL DEFAULT '',
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'cashier',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    mobile_verified TINYINT(1) NOT NULL DEFAULT 0,
    mobile_verified_at DATETIME NULL,
    email_verified TINYINT(1) NOT NULL DEFAULT 0,
    email_verified_at DATETIME NULL,
    two_factor_enabled TINYINT(1) NOT NULL DEFAULT 0,
    last_login_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_users_email (email),
    UNIQUE KEY uq_users_phone (phone),
    INDEX ix_users_shop_id (shop_id),
    INDEX ix_users_shop_role (shop_id, role),
    CONSTRAINT fk_users_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS pending_registrations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    mobile VARCHAR(20) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    shop_name VARCHAR(160) NOT NULL,
    business_type VARCHAR(80) NOT NULL,
    email VARCHAR(150) NULL,
    address TEXT NOT NULL,
    state_code VARCHAR(4) NOT NULL,
    gstin VARCHAR(20) NOT NULL DEFAULT '',
    invoice_prefix VARCHAR(12) NOT NULL DEFAULT 'INV',
    password_hash VARCHAR(255) NOT NULL,
    expires_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS otp_challenges (
    id INT AUTO_INCREMENT PRIMARY KEY,
    mobile VARCHAR(20) NOT NULL,
    purpose VARCHAR(20) NOT NULL,
    otp_hash VARCHAR(64) NOT NULL,
    expires_at DATETIME NOT NULL,
    resend_available_at DATETIME NOT NULL,
    attempts INT NOT NULL DEFAULT 0,
    send_count INT NOT NULL DEFAULT 1,
    window_started_at DATETIME NOT NULL,
    consumed_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_otp_mobile_purpose (mobile, purpose),
    INDEX ix_otp_mobile_purpose (mobile, purpose)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS user_sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    session_id VARCHAR(64) NOT NULL UNIQUE,
    device_name VARCHAR(100) NOT NULL DEFAULT '',
    browser VARCHAR(100) NOT NULL DEFAULT '',
    ip_address VARCHAR(64) NOT NULL DEFAULT '',
    last_active_at DATETIME NOT NULL,
    expires_at DATETIME NOT NULL,
    revoked_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_user_sessions_user_id (user_id),
    CONSTRAINT fk_user_sessions_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS shop_sync_state (
    shop_id INT PRIMARY KEY,
    revision INT NOT NULL DEFAULT 0,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_sync_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS backup_snapshots (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shop_id INT NOT NULL,
    file_path VARCHAR(255) NOT NULL,
    revision INT NOT NULL DEFAULT 0,
    size_bytes INT NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_backup_shop_created (shop_id, created_at),
    CONSTRAINT fk_backup_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS integration_states (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shop_id INT NOT NULL,
    service_key VARCHAR(50) NOT NULL,
    provider VARCHAR(100) NOT NULL,
    enabled TINYINT(1) NOT NULL DEFAULT 1,
    status VARCHAR(30) NOT NULL DEFAULT 'not_configured',
    last_success_at DATETIME NULL,
    last_error TEXT NOT NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_integration_states_shop_key (shop_id, service_key),
    INDEX ix_integration_states_shop_status (shop_id, status),
    CONSTRAINT fk_integration_states_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    token VARCHAR(128) NOT NULL UNIQUE,
    expires_at DATETIME NOT NULL,
    used_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_prt_user_id (user_id),
    CONSTRAINT fk_prt_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS email_verification_tokens (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    token VARCHAR(128) NOT NULL,
    expires_at DATETIME NOT NULL,
    used_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_email_verification_tokens_token (token),
    INDEX ix_email_verification_tokens_user (user_id),
    CONSTRAINT fk_email_verification_tokens_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shop_id INT NOT NULL,
    name VARCHAR(100) NOT NULL,
    description VARCHAR(255) NOT NULL DEFAULT '',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_categories_shop_name (shop_id, name),
    INDEX ix_categories_shop_id (shop_id),
    CONSTRAINT fk_categories_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shop_id INT NOT NULL,
    category_id INT NULL,
    name VARCHAR(160) NOT NULL,
    sku VARCHAR(64) NOT NULL,
    hsn_sac VARCHAR(32) NOT NULL DEFAULT '',
    barcode VARCHAR(64) NOT NULL DEFAULT '',
    description TEXT NOT NULL,
    purchase_price DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    selling_price DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    gst_rate DECIMAL(5, 2) NOT NULL DEFAULT 18.00,
    stock_qty DECIMAL(12, 3) NOT NULL DEFAULT 0.000,
    unit VARCHAR(24) NOT NULL DEFAULT 'PCS',
    low_stock_threshold DECIMAL(12, 3) NOT NULL DEFAULT 5.000,
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_products_shop_sku (shop_id, sku),
    INDEX ix_products_shop_id (shop_id),
    INDEX ix_products_category_id (category_id),
    INDEX ix_products_shop_name (shop_id, name),
    INDEX ix_products_shop_barcode (shop_id, barcode),
    CONSTRAINT fk_products_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
    CONSTRAINT fk_products_category FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS customers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shop_id INT NOT NULL,
    name VARCHAR(150) NOT NULL,
    phone VARCHAR(20) NOT NULL,
    email VARCHAR(150) NOT NULL DEFAULT '',
    billing_address TEXT NOT NULL,
    state VARCHAR(80) NOT NULL DEFAULT '',
    state_code VARCHAR(4) NOT NULL DEFAULT '',
    gstin VARCHAR(20) NOT NULL DEFAULT '',
    pan VARCHAR(20) NOT NULL DEFAULT '',
    financial_year VARCHAR(9) NOT NULL DEFAULT '2026-27',
    outstanding_balance DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX ix_customers_shop_id (shop_id),
    INDEX ix_customers_shop_name (shop_id, name),
    INDEX ix_customers_shop_fy (shop_id, financial_year),
    INDEX ix_customers_shop_phone (shop_id, phone),
    CONSTRAINT fk_customers_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS invoices (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shop_id INT NOT NULL,
    customer_id INT NOT NULL,
    created_by_user_id INT NULL,
    invoice_number VARCHAR(40) NOT NULL,
    invoice_date DATE NOT NULL,
    financial_year VARCHAR(9) NOT NULL DEFAULT '2026-27',
    due_date DATE NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'finalized',
    payment_status VARCHAR(20) NOT NULL DEFAULT 'unpaid',
    template_name VARCHAR(32) NOT NULL DEFAULT 'professional_gst',
    supply_type VARCHAR(20) NOT NULL DEFAULT 'intra_state',
    bill_discount_type VARCHAR(16) NOT NULL DEFAULT 'flat',
    bill_discount_value DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    subtotal DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    item_discount_total DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    bill_discount_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    taxable_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    cgst_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    sgst_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    igst_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    tax_total DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    round_off DECIMAL(8, 2) NOT NULL DEFAULT 0.00,
    grand_total DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    paid_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    balance_due DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    payment_notes TEXT NOT NULL,
    invoice_notes TEXT NOT NULL,
    customer_name_override VARCHAR(150) NOT NULL DEFAULT '',
    hide_customer_name TINYINT(1) NOT NULL DEFAULT 0,
    cancelled_reason TEXT NOT NULL,
    cancelled_at DATETIME NULL,
    cancelled_by_user_id INT NULL,
    credit_note_number VARCHAR(40) NOT NULL DEFAULT '',
    pdf_path VARCHAR(255) NOT NULL DEFAULT '',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_invoices_shop_number (shop_id, invoice_number),
    INDEX ix_invoices_shop_id (shop_id),
    INDEX ix_invoices_customer_id (customer_id),
    INDEX ix_invoices_created_by (created_by_user_id),
    INDEX ix_invoices_shop_date (shop_id, invoice_date),
    INDEX ix_invoices_shop_status (shop_id, status, payment_status),
    CONSTRAINT fk_invoices_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
    CONSTRAINT fk_invoices_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE RESTRICT,
    CONSTRAINT fk_invoices_user FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL,
    CONSTRAINT fk_invoices_cancelled_by FOREIGN KEY (cancelled_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS invoice_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shop_id INT NOT NULL,
    invoice_id INT NOT NULL,
    product_id INT NULL,
    product_name_snapshot VARCHAR(160) NOT NULL,
    sku_snapshot VARCHAR(64) NOT NULL DEFAULT '',
    hsn_sac_snapshot VARCHAR(32) NOT NULL DEFAULT '',
    unit_snapshot VARCHAR(24) NOT NULL DEFAULT 'PCS',
    quantity DECIMAL(12, 3) NOT NULL DEFAULT 1.000,
    unit_price DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    discount_type VARCHAR(16) NOT NULL DEFAULT 'flat',
    discount_value DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    discount_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    taxable_value DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    gst_rate DECIMAL(5, 2) NOT NULL DEFAULT 0.00,
    cgst_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    sgst_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    igst_amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    line_total DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    INDEX ix_invoice_items_shop_id (shop_id),
    INDEX ix_invoice_items_invoice_id (invoice_id),
    INDEX ix_invoice_items_product_id (product_id),
    CONSTRAINT fk_items_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
    CONSTRAINT fk_items_invoice FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE CASCADE,
    CONSTRAINT fk_items_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS payments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shop_id INT NOT NULL,
    invoice_id INT NOT NULL,
    customer_id INT NOT NULL,
    recorded_by_user_id INT NULL,
    amount DECIMAL(12, 2) NOT NULL DEFAULT 0.00,
    payment_method VARCHAR(24) NOT NULL DEFAULT 'cash',
    reference_number VARCHAR(80) NOT NULL DEFAULT '',
    notes TEXT NOT NULL,
    paid_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_payments_shop_id (shop_id),
    INDEX ix_payments_invoice_id (invoice_id),
    INDEX ix_payments_customer_id (customer_id),
    INDEX ix_payments_paid_at (paid_at),
    CONSTRAINT fk_payments_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
    CONSTRAINT fk_payments_invoice FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE CASCADE,
    CONSTRAINT fk_payments_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE RESTRICT,
    CONSTRAINT fk_payments_user FOREIGN KEY (recorded_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS audit_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shop_id INT NOT NULL,
    user_id INT NULL,
    action VARCHAR(80) NOT NULL,
    entity_type VARCHAR(50) NOT NULL,
    entity_id INT NULL,
    details TEXT NOT NULL,
    ip_address VARCHAR(64) NOT NULL DEFAULT '',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_audit_shop_id (shop_id),
    INDEX ix_audit_user_id (user_id),
    INDEX ix_audit_action (action),
    INDEX ix_audit_created_at (created_at),
    CONSTRAINT fk_audit_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
    CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Safe upgrades for existing SmartBill databases
ALTER TABLE shops ADD COLUMN IF NOT EXISTS registration_number VARCHAR(100) NOT NULL DEFAULT '';
ALTER TABLE shops ADD COLUMN IF NOT EXISTS stamp_path VARCHAR(255) NOT NULL DEFAULT '';
ALTER TABLE shops ADD COLUMN IF NOT EXISTS pan VARCHAR(20) NOT NULL DEFAULT '';
ALTER TABLE customers ADD COLUMN IF NOT EXISTS pan VARCHAR(20) NOT NULL DEFAULT '';
ALTER TABLE shop_settings ADD COLUMN IF NOT EXISTS account_holder_name VARCHAR(120) NOT NULL DEFAULT '';
ALTER TABLE shop_settings ADD COLUMN IF NOT EXISTS account_type VARCHAR(40) NOT NULL DEFAULT '';
ALTER TABLE shop_settings ADD COLUMN IF NOT EXISTS brand_color VARCHAR(7) NOT NULL DEFAULT '#1E7A45';
ALTER TABLE shop_settings ADD COLUMN IF NOT EXISTS invoice_heading VARCHAR(40) NOT NULL DEFAULT 'INVOICE';
ALTER TABLE shop_settings ADD COLUMN IF NOT EXISTS payment_terms TEXT NOT NULL;
ALTER TABLE shop_settings ADD COLUMN IF NOT EXISTS return_policy TEXT NOT NULL;
ALTER TABLE shop_settings ADD COLUMN IF NOT EXISTS show_gstin TINYINT(1) NOT NULL DEFAULT 1;
ALTER TABLE shop_settings ADD COLUMN IF NOT EXISTS show_pan TINYINT(1) NOT NULL DEFAULT 1;
ALTER TABLE shop_settings ADD COLUMN IF NOT EXISTS show_bank_details TINYINT(1) NOT NULL DEFAULT 1;
ALTER TABLE shop_settings ADD COLUMN IF NOT EXISTS show_upi_qr TINYINT(1) NOT NULL DEFAULT 1;
ALTER TABLE products ADD COLUMN IF NOT EXISTS hsn_sac VARCHAR(32) NOT NULL DEFAULT '';
ALTER TABLE invoice_items ADD COLUMN IF NOT EXISTS hsn_sac_snapshot VARCHAR(32) NOT NULL DEFAULT '';
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS customer_name_override VARCHAR(150) NOT NULL DEFAULT '';
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS hide_customer_name TINYINT(1) NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS karigars (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shop_id INT NOT NULL,
    name VARCHAR(150) NOT NULL,
    mobile VARCHAR(20) NOT NULL,
    address TEXT NOT NULL,
    joining_date DATE NOT NULL,
    work_type VARCHAR(100) NOT NULL DEFAULT '',
    salary_type VARCHAR(20) NOT NULL DEFAULT 'monthly',
    daily_salary DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    monthly_salary DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    opening_balance DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    notes TEXT NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'active',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX ix_karigars_shop_id (shop_id),
    INDEX ix_karigars_shop_name (shop_id, name),
    INDEX ix_karigars_shop_status (shop_id, status),
    CONSTRAINT fk_karigars_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS karigar_salaries (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shop_id INT NOT NULL,
    karigar_id INT NOT NULL,
    salary_type VARCHAR(20) NOT NULL DEFAULT 'monthly',
    salary_month INT NOT NULL,
    salary_year INT NOT NULL,
    working_days DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    daily_rate DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    extra_work_payment DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    bonus DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    deduction DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    advance_adjustment DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    final_amount DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    paid_amount DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    notes TEXT NOT NULL,
    created_by_user_id INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX ix_karigar_salaries_shop_id (shop_id),
    INDEX ix_karigar_salary_shop_period (shop_id, salary_year, salary_month),
    UNIQUE KEY uq_karigar_salary_period (shop_id, karigar_id, salary_year, salary_month),
    CONSTRAINT fk_karigar_salaries_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
    CONSTRAINT fk_karigar_salaries_karigar FOREIGN KEY (karigar_id) REFERENCES karigars(id) ON DELETE RESTRICT,
    CONSTRAINT fk_karigar_salaries_user FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS karigar_transactions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    shop_id INT NOT NULL,
    karigar_id INT NOT NULL,
    salary_id INT NULL,
    transaction_type VARCHAR(30) NOT NULL,
    transaction_date DATE NOT NULL,
    debit_amount DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    credit_amount DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    payment_method VARCHAR(30) NOT NULL DEFAULT 'cash',
    reference_number VARCHAR(100) NOT NULL DEFAULT '',
    description TEXT NOT NULL,
    receipt_path VARCHAR(255) NOT NULL DEFAULT '',
    created_by_user_id INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX ix_karigar_tx_shop_id (shop_id),
    INDEX ix_karigar_tx_karigar_id (karigar_id),
    INDEX ix_karigar_tx_salary_id (salary_id),
    INDEX ix_karigar_tx_type (transaction_type),
    INDEX ix_karigar_tx_shop_karigar (shop_id, karigar_id),
    INDEX ix_karigar_tx_shop_date (shop_id, transaction_date),
    CONSTRAINT fk_karigar_tx_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
    CONSTRAINT fk_karigar_tx_karigar FOREIGN KEY (karigar_id) REFERENCES karigars(id) ON DELETE RESTRICT,
    CONSTRAINT fk_karigar_tx_salary FOREIGN KEY (salary_id) REFERENCES karigar_salaries(id) ON DELETE SET NULL,
    CONSTRAINT fk_karigar_tx_user FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Warranty management
CREATE TABLE IF NOT EXISTS warranties (
  id INT AUTO_INCREMENT PRIMARY KEY,
  shop_id INT NOT NULL,
  warranty_id VARCHAR(40) NOT NULL,
  customer_id INT NOT NULL,
  product_id INT NOT NULL,
  invoice_id INT NULL,
  customer_name VARCHAR(150) NOT NULL,
  mobile_number VARCHAR(20) NOT NULL,
  product_name VARCHAR(160) NOT NULL,
  serial_number VARCHAR(100) NOT NULL,
  invoice_number VARCHAR(40) NOT NULL DEFAULT '',
  purchase_date DATE NOT NULL,
  warranty_start_date DATE NOT NULL,
  warranty_expiry_date DATE NOT NULL,
  status VARCHAR(30) NOT NULL DEFAULT 'active',
  notes TEXT NOT NULL,
  created_by_user_id INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_warranties_shop_warranty_id (shop_id,warranty_id),
  UNIQUE KEY uq_warranties_shop_serial (shop_id,serial_number),
  INDEX ix_warranties_shop_status (shop_id,status),
  INDEX ix_warranties_shop_expiry (shop_id,warranty_expiry_date),
  CONSTRAINT fk_warranties_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
  CONSTRAINT fk_warranties_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE RESTRICT,
  CONSTRAINT fk_warranties_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT,
  CONSTRAINT fk_warranties_invoice FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE SET NULL,
  CONSTRAINT fk_warranties_user FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS warranty_renewals (
  id INT AUTO_INCREMENT PRIMARY KEY,
  shop_id INT NOT NULL,
  warranty_id INT NOT NULL,
  renewal_date DATE NOT NULL,
  renewed_from DATE NOT NULL,
  renewed_to DATE NOT NULL,
  renewal_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  notes TEXT NOT NULL,
  created_by_user_id INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_warranty_renewals_shop_warranty (shop_id,warranty_id),
  CONSTRAINT fk_warranty_renewals_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
  CONSTRAINT fk_warranty_renewals_warranty FOREIGN KEY (warranty_id) REFERENCES warranties(id) ON DELETE CASCADE,
  CONSTRAINT fk_warranty_renewals_user FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS warranty_services (
  id INT AUTO_INCREMENT PRIMARY KEY,
  shop_id INT NOT NULL,
  warranty_id INT NOT NULL,
  service_date DATE NOT NULL,
  issue_description TEXT NOT NULL,
  action_taken TEXT NOT NULL,
  service_status VARCHAR(30) NOT NULL DEFAULT 'open',
  service_cost DECIMAL(12,2) NOT NULL DEFAULT 0,
  notes TEXT NOT NULL,
  created_by_user_id INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_warranty_services_shop_warranty (shop_id,warranty_id),
  CONSTRAINT fk_warranty_services_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
  CONSTRAINT fk_warranty_services_warranty FOREIGN KEY (warranty_id) REFERENCES warranties(id) ON DELETE CASCADE,
  CONSTRAINT fk_warranty_services_user FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Returns and exchanges
CREATE TABLE IF NOT EXISTS return_exchanges (
  id INT AUTO_INCREMENT PRIMARY KEY,
  shop_id INT NOT NULL,
  return_id VARCHAR(40) NOT NULL,
  exchange_id VARCHAR(40) NULL,
  invoice_id INT NOT NULL,
  customer_id INT NOT NULL,
  record_type VARCHAR(20) NOT NULL DEFAULT 'return',
  reason VARCHAR(50) NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'completed',
  returned_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  exchange_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  additional_payment DECIMAL(12,2) NOT NULL DEFAULT 0,
  refund_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  refund_method VARCHAR(30) NOT NULL DEFAULT 'cash',
  notes TEXT NOT NULL,
  created_by_user_id INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_return_exchange_shop_return (shop_id,return_id),
  UNIQUE KEY uq_return_exchange_shop_exchange (shop_id,exchange_id),
  INDEX ix_return_exchange_shop_type (shop_id,record_type),
  CONSTRAINT fk_return_exchange_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
  CONSTRAINT fk_return_exchange_invoice FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE RESTRICT,
  CONSTRAINT fk_return_exchange_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE RESTRICT,
  CONSTRAINT fk_return_exchange_user FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS return_exchange_items (
  id INT AUTO_INCREMENT PRIMARY KEY,
  shop_id INT NOT NULL,
  record_id INT NOT NULL,
  invoice_item_id INT NOT NULL,
  product_id INT NOT NULL,
  quantity DECIMAL(12,3) NOT NULL DEFAULT 1,
  `condition` VARCHAR(30) NOT NULL DEFAULT 'resalable',
  unit_price DECIMAL(12,2) NOT NULL DEFAULT 0,
  returned_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  exchange_product_id INT NULL,
  exchange_quantity DECIMAL(12,3) NOT NULL DEFAULT 0,
  exchange_unit_price DECIMAL(12,2) NOT NULL DEFAULT 0,
  exchange_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  INDEX ix_return_exchange_items_record (record_id,product_id),
  CONSTRAINT fk_return_exchange_item_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
  CONSTRAINT fk_return_exchange_item_record FOREIGN KEY (record_id) REFERENCES return_exchanges(id) ON DELETE CASCADE,
  CONSTRAINT fk_return_exchange_item_invoice_item FOREIGN KEY (invoice_item_id) REFERENCES invoice_items(id) ON DELETE RESTRICT,
  CONSTRAINT fk_return_exchange_item_product FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT,
  CONSTRAINT fk_return_exchange_item_exchange_product FOREIGN KEY (exchange_product_id) REFERENCES products(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Staff attendance and salary
CREATE TABLE IF NOT EXISTS staff_employees (
  id INT AUTO_INCREMENT PRIMARY KEY,
  shop_id INT NOT NULL,
  employee_id VARCHAR(40) NOT NULL,
  name VARCHAR(150) NOT NULL,
  mobile VARCHAR(20) NOT NULL,
  email VARCHAR(150) NOT NULL DEFAULT '',
  address TEXT NOT NULL,
  joining_date DATE NOT NULL,
  designation VARCHAR(100) NOT NULL,
  monthly_salary DECIMAL(12,2) NOT NULL DEFAULT 0,
  profile_photo VARCHAR(255) NOT NULL DEFAULT '',
  status VARCHAR(20) NOT NULL DEFAULT 'active',
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_staff_employees_shop_employee_id (shop_id,employee_id),
  INDEX ix_staff_employees_shop_name (shop_id,name),
  INDEX ix_staff_employees_shop_status (shop_id,status),
  CONSTRAINT fk_staff_employees_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS staff_attendance (
  id INT AUTO_INCREMENT PRIMARY KEY,
  shop_id INT NOT NULL,
  employee_id INT NOT NULL,
  attendance_date DATE NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'present',
  check_in TIME NULL,
  check_out TIME NULL,
  working_hours DECIMAL(5,2) NOT NULL DEFAULT 0,
  notes TEXT NOT NULL,
  created_by_user_id INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_staff_attendance_employee_date (shop_id,employee_id,attendance_date),
  INDEX ix_staff_attendance_shop_date (shop_id,attendance_date),
  CONSTRAINT fk_staff_attendance_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
  CONSTRAINT fk_staff_attendance_employee FOREIGN KEY (employee_id) REFERENCES staff_employees(id) ON DELETE CASCADE,
  CONSTRAINT fk_staff_attendance_user FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS staff_holidays (
  id INT AUTO_INCREMENT PRIMARY KEY,
  shop_id INT NOT NULL,
  holiday_date DATE NOT NULL,
  name VARCHAR(100) NOT NULL,
  is_optional TINYINT(1) NOT NULL DEFAULT 0,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_staff_holidays_shop_date (shop_id,holiday_date),
  CONSTRAINT fk_staff_holidays_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS staff_leave_requests (
  id INT AUTO_INCREMENT PRIMARY KEY,
  shop_id INT NOT NULL,
  employee_id INT NOT NULL,
  start_date DATE NOT NULL,
  end_date DATE NOT NULL,
  leave_type VARCHAR(30) NOT NULL DEFAULT 'casual',
  reason TEXT NOT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'pending',
  reviewed_by_user_id INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_staff_leave_shop_dates (shop_id,start_date,end_date),
  CONSTRAINT fk_staff_leave_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
  CONSTRAINT fk_staff_leave_employee FOREIGN KEY (employee_id) REFERENCES staff_employees(id) ON DELETE CASCADE,
  CONSTRAINT fk_staff_leave_user FOREIGN KEY (reviewed_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS staff_salary_payments (
  id INT AUTO_INCREMENT PRIMARY KEY,
  shop_id INT NOT NULL,
  employee_id INT NOT NULL,
  salary_year INT NOT NULL,
  salary_month INT NOT NULL,
  present_days DECIMAL(5,2) NOT NULL DEFAULT 0,
  absent_days DECIMAL(5,2) NOT NULL DEFAULT 0,
  half_days DECIMAL(5,2) NOT NULL DEFAULT 0,
  leave_days DECIMAL(5,2) NOT NULL DEFAULT 0,
  gross_salary DECIMAL(12,2) NOT NULL DEFAULT 0,
  deductions DECIMAL(12,2) NOT NULL DEFAULT 0,
  additions DECIMAL(12,2) NOT NULL DEFAULT 0,
  net_salary DECIMAL(12,2) NOT NULL DEFAULT 0,
  paid_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  payment_method VARCHAR(30) NOT NULL DEFAULT 'cash',
  payment_date DATE NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'calculated',
  created_by_user_id INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_staff_salary_period (shop_id,employee_id,salary_year,salary_month),
  INDEX ix_staff_salary_shop_period (shop_id,salary_year,salary_month),
  CONSTRAINT fk_staff_salary_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
  CONSTRAINT fk_staff_salary_employee FOREIGN KEY (employee_id) REFERENCES staff_employees(id) ON DELETE CASCADE,
  CONSTRAINT fk_staff_salary_user FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Credit and debit customer ledger
CREATE TABLE IF NOT EXISTS customer_ledgers (
  id INT AUTO_INCREMENT PRIMARY KEY,
  shop_id INT NOT NULL,
  customer_id INT NOT NULL,
  invoice_id INT NULL,
  ledger_id VARCHAR(40) NOT NULL,
  transaction_key VARCHAR(80) NOT NULL,
  transaction_date DATE NOT NULL,
  entry_type VARCHAR(20) NOT NULL,
  description VARCHAR(255) NOT NULL,
  invoice_number VARCHAR(40) NOT NULL DEFAULT '',
  payment_method VARCHAR(30) NOT NULL DEFAULT 'cash',
  reference_number VARCHAR(80) NOT NULL DEFAULT '',
  debit_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  credit_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  balance_after DECIMAL(12,2) NOT NULL DEFAULT 0,
  created_by_user_id INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_customer_ledgers_shop_ledger_id (shop_id,ledger_id),
  UNIQUE KEY uq_customer_ledgers_shop_transaction_key (shop_id,transaction_key),
  INDEX ix_customer_ledgers_shop_customer_date (shop_id,customer_id,transaction_date),
  INDEX ix_customer_ledgers_shop_invoice (shop_id,invoice_id),
  CONSTRAINT fk_customer_ledgers_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
  CONSTRAINT fk_customer_ledgers_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE RESTRICT,
  CONSTRAINT fk_customer_ledgers_invoice FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE SET NULL,
  CONSTRAINT fk_customer_ledgers_user FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS customer_ledger_statements (
  id INT AUTO_INCREMENT PRIMARY KEY,
  shop_id INT NOT NULL,
  customer_id INT NOT NULL,
  statement_id VARCHAR(40) NOT NULL UNIQUE,
  date_from DATE NOT NULL,
  date_to DATE NOT NULL,
  opening_balance DECIMAL(12,2) NOT NULL DEFAULT 0,
  closing_balance DECIMAL(12,2) NOT NULL DEFAULT 0,
  generated_by_user_id INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX ix_ledger_statements_shop_customer (shop_id,customer_id),
  CONSTRAINT fk_ledger_statements_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
  CONSTRAINT fk_ledger_statements_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE,
  CONSTRAINT fk_ledger_statements_user FOREIGN KEY (generated_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Coupon and offer management
CREATE TABLE IF NOT EXISTS coupon_offers (
  id INT AUTO_INCREMENT PRIMARY KEY,
  shop_id INT NOT NULL,
  offer_id VARCHAR(40) NOT NULL,
  offer_name VARCHAR(150) NOT NULL,
  coupon_code VARCHAR(64) NOT NULL,
  description TEXT NOT NULL,
  offer_type VARCHAR(40) NOT NULL DEFAULT 'flat',
  discount_type VARCHAR(20) NOT NULL DEFAULT 'flat',
  discount_value DECIMAL(12,2) NOT NULL DEFAULT 0,
  minimum_purchase DECIMAL(12,2) NOT NULL DEFAULT 0,
  maximum_discount DECIMAL(12,2) NOT NULL DEFAULT 0,
  start_date DATE NOT NULL,
  end_date DATE NOT NULL,
  applicable_product_ids TEXT NOT NULL,
  applicable_category_ids TEXT NOT NULL,
  applicable_customer_ids TEXT NOT NULL,
  minimum_quantity DECIMAL(12,3) NOT NULL DEFAULT 0,
  maximum_usage INT NOT NULL DEFAULT 0,
  per_customer_usage INT NOT NULL DEFAULT 0,
  buy_quantity INT NOT NULL DEFAULT 0,
  get_quantity INT NOT NULL DEFAULT 0,
  stackable TINYINT(1) NOT NULL DEFAULT 0,
  is_active TINYINT(1) NOT NULL DEFAULT 1,
  created_by_user_id INT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_coupon_offers_shop_code (shop_id,coupon_code),
  UNIQUE KEY uq_coupon_offers_shop_offer_id (shop_id,offer_id),
  INDEX ix_coupon_offers_shop_status (shop_id,is_active,end_date),
  CONSTRAINT fk_coupon_offers_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
  CONSTRAINT fk_coupon_offers_user FOREIGN KEY (created_by_user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS coupon_usages (
  id INT AUTO_INCREMENT PRIMARY KEY,
  shop_id INT NOT NULL,
  offer_id INT NOT NULL,
  customer_id INT NOT NULL,
  invoice_id INT NOT NULL,
  usage_key VARCHAR(80) NOT NULL,
  coupon_code VARCHAR(64) NOT NULL,
  discount_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  original_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  final_amount DECIMAL(12,2) NOT NULL DEFAULT 0,
  used_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  UNIQUE KEY uq_coupon_usages_shop_usage_key (shop_id,usage_key),
  INDEX ix_coupon_usages_shop_offer (shop_id,offer_id),
  INDEX ix_coupon_usages_shop_customer (shop_id,customer_id),
  CONSTRAINT fk_coupon_usages_shop FOREIGN KEY (shop_id) REFERENCES shops(id) ON DELETE CASCADE,
  CONSTRAINT fk_coupon_usages_offer FOREIGN KEY (offer_id) REFERENCES coupon_offers(id) ON DELETE RESTRICT,
  CONSTRAINT fk_coupon_usages_customer FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE RESTRICT,
  CONSTRAINT fk_coupon_usages_invoice FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

ALTER TABLE invoices ADD COLUMN IF NOT EXISTS coupon_offer_id INT NULL;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS coupon_code VARCHAR(64) NOT NULL DEFAULT '';
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS coupon_name VARCHAR(150) NOT NULL DEFAULT '';
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS coupon_discount DECIMAL(12,2) NOT NULL DEFAULT 0;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS previous_outstanding DECIMAL(12,2) NOT NULL DEFAULT 0;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS current_invoice_outstanding DECIMAL(12,2) NOT NULL DEFAULT 0;
ALTER TABLE invoices ADD COLUMN IF NOT EXISTS total_customer_outstanding DECIMAL(12,2) NOT NULL DEFAULT 0;
