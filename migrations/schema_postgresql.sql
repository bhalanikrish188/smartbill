-- Generated from SmartBill SQLAlchemy metadata.
-- Apply with: psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/schema_postgresql.sql
BEGIN;
CREATE SCHEMA IF NOT EXISTS public;
SET search_path TO public;


CREATE TABLE otp_challenges (
	id SERIAL NOT NULL,
	mobile VARCHAR(20) NOT NULL,
	purpose VARCHAR(20) NOT NULL,
	otp_hash VARCHAR(64) NOT NULL,
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	resend_available_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	attempts INTEGER NOT NULL,
	send_count INTEGER NOT NULL,
	window_started_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	consumed_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_otp_mobile_purpose UNIQUE (mobile, purpose)
);


CREATE TABLE pending_registrations (
	id SERIAL NOT NULL,
	mobile VARCHAR(20) NOT NULL,
	full_name VARCHAR(120) NOT NULL,
	shop_name VARCHAR(160) NOT NULL,
	business_type VARCHAR(80) NOT NULL,
	email VARCHAR(150),
	address TEXT NOT NULL,
	state_code VARCHAR(4) NOT NULL,
	gstin VARCHAR(20) NOT NULL,
	invoice_prefix VARCHAR(12) NOT NULL,
	password_hash VARCHAR(255) NOT NULL,
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id)
);


CREATE TABLE shops (
	id SERIAL NOT NULL,
	name VARCHAR(160) NOT NULL,
	owner_name VARCHAR(120) NOT NULL,
	business_type VARCHAR(80) NOT NULL,
	address TEXT NOT NULL,
	state VARCHAR(80) NOT NULL,
	state_code VARCHAR(4) NOT NULL,
	phone VARCHAR(20) NOT NULL,
	email VARCHAR(150) NOT NULL,
	gstin VARCHAR(20) NOT NULL,
	pan VARCHAR(20) NOT NULL,
	registration_number VARCHAR(100) NOT NULL,
	logo_path VARCHAR(255) NOT NULL,
	stamp_path VARCHAR(255) NOT NULL,
	signature_path VARCHAR(255) NOT NULL,
	is_active BOOLEAN NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id)
);


CREATE TABLE backup_snapshots (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	file_path VARCHAR(255) NOT NULL,
	revision INTEGER NOT NULL,
	size_bytes INTEGER NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE
);


CREATE TABLE categories (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	description VARCHAR(255) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_categories_shop_name UNIQUE (shop_id, name),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE
);


CREATE TABLE customers (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	name VARCHAR(150) NOT NULL,
	phone VARCHAR(20) NOT NULL,
	email VARCHAR(150) NOT NULL,
	billing_address TEXT NOT NULL,
	state VARCHAR(80) NOT NULL,
	state_code VARCHAR(4) NOT NULL,
	gstin VARCHAR(20) NOT NULL,
	pan VARCHAR(20) NOT NULL,
	financial_year VARCHAR(9) NOT NULL,
	outstanding_balance NUMERIC(12, 2) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE
);


CREATE TABLE expense_categories (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	name VARCHAR(100) NOT NULL,
	description VARCHAR(255) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_expense_categories_shop_name UNIQUE (shop_id, name),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE
);


CREATE TABLE integration_states (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	service_key VARCHAR(50) NOT NULL,
	provider VARCHAR(100) NOT NULL,
	enabled BOOLEAN NOT NULL,
	status VARCHAR(30) NOT NULL,
	last_success_at TIMESTAMP WITHOUT TIME ZONE,
	last_error TEXT NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_integration_states_shop_key UNIQUE (shop_id, service_key),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE
);


CREATE TABLE karigars (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	name VARCHAR(150) NOT NULL,
	mobile VARCHAR(20) NOT NULL,
	address TEXT NOT NULL,
	joining_date DATE NOT NULL,
	work_type VARCHAR(100) NOT NULL,
	salary_type VARCHAR(20) NOT NULL,
	daily_salary NUMERIC(12, 2) NOT NULL,
	monthly_salary NUMERIC(12, 2) NOT NULL,
	opening_balance NUMERIC(12, 2) NOT NULL,
	notes TEXT NOT NULL,
	status VARCHAR(20) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE
);


CREATE TABLE shop_settings (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	invoice_prefix VARCHAR(20) NOT NULL,
	next_invoice_seq INTEGER NOT NULL,
	next_credit_note_seq INTEGER NOT NULL,
	default_template VARCHAR(32) NOT NULL,
	bank_name VARCHAR(120) NOT NULL,
	account_holder_name VARCHAR(120) NOT NULL,
	account_number VARCHAR(60) NOT NULL,
	ifsc_code VARCHAR(20) NOT NULL,
	account_type VARCHAR(40) NOT NULL,
	branch_name VARCHAR(120) NOT NULL,
	brand_color VARCHAR(7) NOT NULL,
	invoice_heading VARCHAR(40) NOT NULL,
	payment_terms TEXT NOT NULL,
	return_policy TEXT NOT NULL,
	show_gstin BOOLEAN NOT NULL,
	show_pan BOOLEAN NOT NULL,
	show_bank_details BOOLEAN NOT NULL,
	show_upi_qr BOOLEAN NOT NULL,
	upi_id VARCHAR(100) NOT NULL,
	invoice_footer TEXT NOT NULL,
	terms_conditions TEXT NOT NULL,
	rounding_mode VARCHAR(20) NOT NULL,
	enable_igst_auto BOOLEAN NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE
);


CREATE TABLE shop_sync_state (
	shop_id INTEGER NOT NULL,
	revision INTEGER NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (shop_id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE
);


CREATE TABLE staff_employees (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	employee_id VARCHAR(40) NOT NULL,
	name VARCHAR(150) NOT NULL,
	mobile VARCHAR(20) NOT NULL,
	email VARCHAR(150) NOT NULL,
	address TEXT NOT NULL,
	joining_date DATE NOT NULL,
	designation VARCHAR(100) NOT NULL,
	monthly_salary NUMERIC(12, 2) NOT NULL,
	profile_photo VARCHAR(255) NOT NULL,
	status VARCHAR(20) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_staff_employees_shop_employee_id UNIQUE (shop_id, employee_id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE
);


CREATE TABLE staff_holidays (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	holiday_date DATE NOT NULL,
	name VARCHAR(100) NOT NULL,
	is_optional BOOLEAN NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_staff_holidays_shop_date UNIQUE (shop_id, holiday_date),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE
);


CREATE TABLE suppliers (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	name VARCHAR(150) NOT NULL,
	phone VARCHAR(20) NOT NULL,
	email VARCHAR(150) NOT NULL,
	address TEXT NOT NULL,
	gstin VARCHAR(20) NOT NULL,
	pan VARCHAR(20) NOT NULL,
	opening_balance NUMERIC(12, 2) NOT NULL,
	outstanding_balance NUMERIC(12, 2) NOT NULL,
	status VARCHAR(20) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_suppliers_shop_phone UNIQUE (shop_id, phone),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE
);


CREATE TABLE users (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	full_name VARCHAR(120) NOT NULL,
	email VARCHAR(150),
	phone VARCHAR(20) NOT NULL,
	password_hash VARCHAR(255) NOT NULL,
	role VARCHAR(20) NOT NULL,
	is_active BOOLEAN NOT NULL,
	mobile_verified BOOLEAN NOT NULL,
	mobile_verified_at TIMESTAMP WITHOUT TIME ZONE,
	email_verified BOOLEAN NOT NULL,
	email_verified_at TIMESTAMP WITHOUT TIME ZONE,
	two_factor_enabled BOOLEAN NOT NULL,
	last_login_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_users_email UNIQUE (email),
	CONSTRAINT uq_users_phone UNIQUE (phone),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE
);


CREATE TABLE audit_logs (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	user_id INTEGER,
	action VARCHAR(80) NOT NULL,
	entity_type VARCHAR(50) NOT NULL,
	entity_id INTEGER,
	details TEXT NOT NULL,
	ip_address VARCHAR(64) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE bank_transactions (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	transaction_key VARCHAR(80) NOT NULL,
	transaction_date DATE NOT NULL,
	transaction_type VARCHAR(20) NOT NULL,
	amount NUMERIC(12, 2) NOT NULL,
	bank_name VARCHAR(120) NOT NULL,
	account_last4 VARCHAR(4) NOT NULL,
	reference_number VARCHAR(80) NOT NULL,
	description TEXT NOT NULL,
	recorded_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_bank_transactions_shop_key UNIQUE (shop_id, transaction_key),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(recorded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE cash_registers (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	register_date DATE NOT NULL,
	opening_cash NUMERIC(12, 2) NOT NULL,
	closing_cash NUMERIC(12, 2) NOT NULL,
	expected_cash NUMERIC(12, 2) NOT NULL,
	difference NUMERIC(12, 2) NOT NULL,
	status VARCHAR(20) NOT NULL,
	created_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_cash_registers_shop_date UNIQUE (shop_id, register_date),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE coupon_offers (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	offer_id VARCHAR(40) NOT NULL,
	offer_name VARCHAR(150) NOT NULL,
	coupon_code VARCHAR(64) NOT NULL,
	description TEXT NOT NULL,
	offer_type VARCHAR(40) NOT NULL,
	discount_type VARCHAR(20) NOT NULL,
	discount_value NUMERIC(12, 2) NOT NULL,
	minimum_purchase NUMERIC(12, 2) NOT NULL,
	maximum_discount NUMERIC(12, 2) NOT NULL,
	start_date DATE NOT NULL,
	end_date DATE NOT NULL,
	applicable_product_ids TEXT NOT NULL,
	applicable_category_ids TEXT NOT NULL,
	applicable_customer_ids TEXT NOT NULL,
	minimum_quantity NUMERIC(12, 3) NOT NULL,
	maximum_usage INTEGER NOT NULL,
	per_customer_usage INTEGER NOT NULL,
	buy_quantity INTEGER NOT NULL,
	get_quantity INTEGER NOT NULL,
	stackable BOOLEAN NOT NULL,
	is_active BOOLEAN NOT NULL,
	created_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_coupon_offers_shop_code UNIQUE (shop_id, coupon_code),
	CONSTRAINT uq_coupon_offers_shop_offer_id UNIQUE (shop_id, offer_id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE customer_ledger_statements (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	customer_id INTEGER NOT NULL,
	statement_id VARCHAR(40) NOT NULL,
	date_from DATE NOT NULL,
	date_to DATE NOT NULL,
	opening_balance NUMERIC(12, 2) NOT NULL,
	closing_balance NUMERIC(12, 2) NOT NULL,
	generated_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE CASCADE,
	UNIQUE (statement_id),
	FOREIGN KEY(generated_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE email_verification_tokens (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
	token VARCHAR(128) NOT NULL,
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	used_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);


CREATE TABLE expenses (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	category_id INTEGER,
	created_by_user_id INTEGER,
	expense_number VARCHAR(40) NOT NULL,
	expense_date DATE NOT NULL,
	amount NUMERIC(12, 2) NOT NULL,
	tax_amount NUMERIC(12, 2) NOT NULL,
	payment_method VARCHAR(30) NOT NULL,
	vendor_name VARCHAR(150) NOT NULL,
	description TEXT NOT NULL,
	status VARCHAR(20) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_expenses_shop_number UNIQUE (shop_id, expense_number),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(category_id) REFERENCES expense_categories (id) ON DELETE SET NULL,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE karigar_salaries (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	karigar_id INTEGER NOT NULL,
	salary_type VARCHAR(20) NOT NULL,
	salary_month INTEGER NOT NULL,
	salary_year INTEGER NOT NULL,
	working_days NUMERIC(5, 2) NOT NULL,
	daily_rate NUMERIC(12, 2) NOT NULL,
	extra_work_payment NUMERIC(12, 2) NOT NULL,
	bonus NUMERIC(12, 2) NOT NULL,
	deduction NUMERIC(12, 2) NOT NULL,
	advance_adjustment NUMERIC(12, 2) NOT NULL,
	final_amount NUMERIC(12, 2) NOT NULL,
	paid_amount NUMERIC(12, 2) NOT NULL,
	status VARCHAR(20) NOT NULL,
	notes TEXT NOT NULL,
	created_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_karigar_salary_period UNIQUE (shop_id, karigar_id, salary_year, salary_month),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(karigar_id) REFERENCES karigars (id) ON DELETE RESTRICT,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE password_reset_tokens (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
	token VARCHAR(128) NOT NULL,
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	used_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);


CREATE TABLE products (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	category_id INTEGER,
	name VARCHAR(160) NOT NULL,
	sku VARCHAR(64) NOT NULL,
	hsn_sac VARCHAR(32) NOT NULL,
	barcode VARCHAR(64) NOT NULL,
	description TEXT NOT NULL,
	purchase_price NUMERIC(12, 2) NOT NULL,
	selling_price NUMERIC(12, 2) NOT NULL,
	gst_rate NUMERIC(5, 2) NOT NULL,
	stock_qty NUMERIC(12, 3) NOT NULL,
	unit VARCHAR(24) NOT NULL,
	low_stock_threshold NUMERIC(12, 3) NOT NULL,
	is_active BOOLEAN NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_products_shop_sku UNIQUE (shop_id, sku),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(category_id) REFERENCES categories (id) ON DELETE SET NULL
);


CREATE TABLE purchase_invoices (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	supplier_id INTEGER NOT NULL,
	created_by_user_id INTEGER,
	purchase_number VARCHAR(40) NOT NULL,
	purchase_date DATE NOT NULL,
	due_date DATE,
	status VARCHAR(20) NOT NULL,
	subtotal NUMERIC(12, 2) NOT NULL,
	tax_total NUMERIC(12, 2) NOT NULL,
	grand_total NUMERIC(12, 2) NOT NULL,
	paid_amount NUMERIC(12, 2) NOT NULL,
	balance_due NUMERIC(12, 2) NOT NULL,
	notes TEXT NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_purchase_invoices_shop_number UNIQUE (shop_id, purchase_number),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(supplier_id) REFERENCES suppliers (id) ON DELETE RESTRICT,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE staff_attendance (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	employee_id INTEGER NOT NULL,
	attendance_date DATE NOT NULL,
	status VARCHAR(20) NOT NULL,
	check_in TIME WITHOUT TIME ZONE,
	check_out TIME WITHOUT TIME ZONE,
	working_hours NUMERIC(5, 2) NOT NULL,
	notes TEXT NOT NULL,
	created_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_staff_attendance_employee_date UNIQUE (shop_id, employee_id, attendance_date),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(employee_id) REFERENCES staff_employees (id) ON DELETE CASCADE,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE staff_leave_requests (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	employee_id INTEGER NOT NULL,
	start_date DATE NOT NULL,
	end_date DATE NOT NULL,
	leave_type VARCHAR(30) NOT NULL,
	reason TEXT NOT NULL,
	status VARCHAR(20) NOT NULL,
	reviewed_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(employee_id) REFERENCES staff_employees (id) ON DELETE CASCADE,
	FOREIGN KEY(reviewed_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE staff_salary_payments (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	employee_id INTEGER NOT NULL,
	salary_year INTEGER NOT NULL,
	salary_month INTEGER NOT NULL,
	present_days NUMERIC(5, 2) NOT NULL,
	absent_days NUMERIC(5, 2) NOT NULL,
	half_days NUMERIC(5, 2) NOT NULL,
	leave_days NUMERIC(5, 2) NOT NULL,
	gross_salary NUMERIC(12, 2) NOT NULL,
	deductions NUMERIC(12, 2) NOT NULL,
	additions NUMERIC(12, 2) NOT NULL,
	net_salary NUMERIC(12, 2) NOT NULL,
	paid_amount NUMERIC(12, 2) NOT NULL,
	payment_method VARCHAR(30) NOT NULL,
	payment_date DATE,
	status VARCHAR(20) NOT NULL,
	created_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_staff_salary_period UNIQUE (shop_id, employee_id, salary_year, salary_month),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(employee_id) REFERENCES staff_employees (id) ON DELETE CASCADE,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE user_sessions (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
	session_id VARCHAR(64) NOT NULL,
	device_name VARCHAR(100) NOT NULL,
	browser VARCHAR(100) NOT NULL,
	ip_address VARCHAR(64) NOT NULL,
	last_active_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	revoked_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);


CREATE TABLE invoices (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	customer_id INTEGER NOT NULL,
	created_by_user_id INTEGER,
	invoice_number VARCHAR(40) NOT NULL,
	invoice_date DATE NOT NULL,
	financial_year VARCHAR(9) NOT NULL,
	due_date DATE,
	status VARCHAR(20) NOT NULL,
	payment_status VARCHAR(20) NOT NULL,
	template_name VARCHAR(32) NOT NULL,
	supply_type VARCHAR(20) NOT NULL,
	bill_discount_type VARCHAR(16) NOT NULL,
	bill_discount_value NUMERIC(12, 2) NOT NULL,
	subtotal NUMERIC(12, 2) NOT NULL,
	item_discount_total NUMERIC(12, 2) NOT NULL,
	bill_discount_amount NUMERIC(12, 2) NOT NULL,
	taxable_amount NUMERIC(12, 2) NOT NULL,
	cgst_amount NUMERIC(12, 2) NOT NULL,
	sgst_amount NUMERIC(12, 2) NOT NULL,
	igst_amount NUMERIC(12, 2) NOT NULL,
	tax_total NUMERIC(12, 2) NOT NULL,
	round_off NUMERIC(8, 2) NOT NULL,
	grand_total NUMERIC(12, 2) NOT NULL,
	paid_amount NUMERIC(12, 2) NOT NULL,
	balance_due NUMERIC(12, 2) NOT NULL,
	coupon_offer_id INTEGER,
	coupon_code VARCHAR(64) NOT NULL,
	coupon_name VARCHAR(150) NOT NULL,
	coupon_discount NUMERIC(12, 2) NOT NULL,
	previous_outstanding NUMERIC(12, 2) NOT NULL,
	current_invoice_outstanding NUMERIC(12, 2) NOT NULL,
	total_customer_outstanding NUMERIC(12, 2) NOT NULL,
	payment_notes TEXT NOT NULL,
	invoice_notes TEXT NOT NULL,
	customer_name_override VARCHAR(150) NOT NULL,
	hide_customer_name BOOLEAN NOT NULL,
	cancelled_reason TEXT NOT NULL,
	cancelled_at TIMESTAMP WITHOUT TIME ZONE,
	cancelled_by_user_id INTEGER,
	credit_note_number VARCHAR(40) NOT NULL,
	pdf_path VARCHAR(255) NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_invoices_shop_number UNIQUE (shop_id, invoice_number),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL,
	FOREIGN KEY(coupon_offer_id) REFERENCES coupon_offers (id) ON DELETE SET NULL,
	FOREIGN KEY(cancelled_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE karigar_transactions (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	karigar_id INTEGER NOT NULL,
	salary_id INTEGER,
	transaction_type VARCHAR(30) NOT NULL,
	transaction_date DATE NOT NULL,
	debit_amount NUMERIC(12, 2) NOT NULL,
	credit_amount NUMERIC(12, 2) NOT NULL,
	payment_method VARCHAR(30) NOT NULL,
	reference_number VARCHAR(100) NOT NULL,
	description TEXT NOT NULL,
	receipt_path VARCHAR(255) NOT NULL,
	created_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(karigar_id) REFERENCES karigars (id) ON DELETE RESTRICT,
	FOREIGN KEY(salary_id) REFERENCES karigar_salaries (id) ON DELETE SET NULL,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE product_expiry_records (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	product_id INTEGER NOT NULL,
	batch_number VARCHAR(80) NOT NULL,
	expiry_date DATE NOT NULL,
	quantity NUMERIC(12, 3) NOT NULL,
	status VARCHAR(20) NOT NULL,
	notes TEXT NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE RESTRICT
);


CREATE TABLE product_price_history (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	product_id INTEGER NOT NULL,
	old_purchase_price NUMERIC(12, 2) NOT NULL,
	old_selling_price NUMERIC(12, 2) NOT NULL,
	new_purchase_price NUMERIC(12, 2) NOT NULL,
	new_selling_price NUMERIC(12, 2) NOT NULL,
	changed_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE RESTRICT,
	FOREIGN KEY(changed_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE purchase_items (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	purchase_invoice_id INTEGER NOT NULL,
	product_id INTEGER,
	product_name_snapshot VARCHAR(160) NOT NULL,
	sku_snapshot VARCHAR(64) NOT NULL,
	quantity NUMERIC(12, 3) NOT NULL,
	unit_price NUMERIC(12, 2) NOT NULL,
	gst_rate NUMERIC(5, 2) NOT NULL,
	taxable_value NUMERIC(12, 2) NOT NULL,
	tax_total NUMERIC(12, 2) NOT NULL,
	line_total NUMERIC(12, 2) NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(purchase_invoice_id) REFERENCES purchase_invoices (id) ON DELETE CASCADE,
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE RESTRICT
);


CREATE TABLE stock_transactions (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	product_id INTEGER NOT NULL,
	transaction_key VARCHAR(80) NOT NULL,
	transaction_type VARCHAR(30) NOT NULL,
	quantity NUMERIC(12, 3) NOT NULL,
	previous_quantity NUMERIC(12, 3) NOT NULL,
	new_quantity NUMERIC(12, 3) NOT NULL,
	reference_type VARCHAR(40) NOT NULL,
	reference_id INTEGER,
	notes TEXT NOT NULL,
	created_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_stock_transactions_shop_key UNIQUE (shop_id, transaction_key),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE RESTRICT,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE supplier_ledgers (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	supplier_id INTEGER NOT NULL,
	purchase_invoice_id INTEGER,
	transaction_key VARCHAR(80) NOT NULL,
	transaction_date DATE NOT NULL,
	entry_type VARCHAR(20) NOT NULL,
	description VARCHAR(255) NOT NULL,
	debit_amount NUMERIC(12, 2) NOT NULL,
	credit_amount NUMERIC(12, 2) NOT NULL,
	balance_after NUMERIC(12, 2) NOT NULL,
	created_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_supplier_ledgers_shop_key UNIQUE (shop_id, transaction_key),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(supplier_id) REFERENCES suppliers (id) ON DELETE RESTRICT,
	FOREIGN KEY(purchase_invoice_id) REFERENCES purchase_invoices (id) ON DELETE SET NULL,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE supplier_payments (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	supplier_id INTEGER NOT NULL,
	purchase_invoice_id INTEGER,
	transaction_key VARCHAR(80) NOT NULL,
	amount NUMERIC(12, 2) NOT NULL,
	payment_method VARCHAR(30) NOT NULL,
	reference_number VARCHAR(80) NOT NULL,
	notes TEXT NOT NULL,
	paid_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	recorded_by_user_id INTEGER,
	PRIMARY KEY (id),
	CONSTRAINT uq_supplier_payments_shop_key UNIQUE (shop_id, transaction_key),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(supplier_id) REFERENCES suppliers (id) ON DELETE RESTRICT,
	FOREIGN KEY(purchase_invoice_id) REFERENCES purchase_invoices (id) ON DELETE RESTRICT,
	FOREIGN KEY(recorded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE cashbook_transactions (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	transaction_key VARCHAR(80) NOT NULL,
	transaction_date DATE NOT NULL,
	transaction_type VARCHAR(20) NOT NULL,
	amount NUMERIC(12, 2) NOT NULL,
	payment_method VARCHAR(30) NOT NULL,
	reference_number VARCHAR(80) NOT NULL,
	description TEXT NOT NULL,
	invoice_id INTEGER,
	purchase_invoice_id INTEGER,
	expense_id INTEGER,
	recorded_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_cashbook_transactions_shop_key UNIQUE (shop_id, transaction_key),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(invoice_id) REFERENCES invoices (id) ON DELETE SET NULL,
	FOREIGN KEY(purchase_invoice_id) REFERENCES purchase_invoices (id) ON DELETE SET NULL,
	FOREIGN KEY(expense_id) REFERENCES expenses (id) ON DELETE SET NULL,
	FOREIGN KEY(recorded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE coupon_usages (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	offer_id INTEGER NOT NULL,
	customer_id INTEGER NOT NULL,
	invoice_id INTEGER NOT NULL,
	usage_key VARCHAR(80) NOT NULL,
	coupon_code VARCHAR(64) NOT NULL,
	discount_amount NUMERIC(12, 2) NOT NULL,
	original_amount NUMERIC(12, 2) NOT NULL,
	final_amount NUMERIC(12, 2) NOT NULL,
	used_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_coupon_usages_shop_usage_key UNIQUE (shop_id, usage_key),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(offer_id) REFERENCES coupon_offers (id) ON DELETE RESTRICT,
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT,
	FOREIGN KEY(invoice_id) REFERENCES invoices (id) ON DELETE RESTRICT
);


CREATE TABLE customer_ledgers (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	customer_id INTEGER NOT NULL,
	invoice_id INTEGER,
	ledger_id VARCHAR(40) NOT NULL,
	transaction_key VARCHAR(80) NOT NULL,
	transaction_date DATE NOT NULL,
	entry_type VARCHAR(20) NOT NULL,
	description VARCHAR(255) NOT NULL,
	invoice_number VARCHAR(40) NOT NULL,
	payment_method VARCHAR(30) NOT NULL,
	reference_number VARCHAR(80) NOT NULL,
	debit_amount NUMERIC(12, 2) NOT NULL,
	credit_amount NUMERIC(12, 2) NOT NULL,
	balance_after NUMERIC(12, 2) NOT NULL,
	created_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_customer_ledgers_shop_ledger_id UNIQUE (shop_id, ledger_id),
	CONSTRAINT uq_customer_ledgers_shop_transaction_key UNIQUE (shop_id, transaction_key),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT,
	FOREIGN KEY(invoice_id) REFERENCES invoices (id) ON DELETE SET NULL,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE invoice_items (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	invoice_id INTEGER NOT NULL,
	product_id INTEGER,
	product_name_snapshot VARCHAR(160) NOT NULL,
	sku_snapshot VARCHAR(64) NOT NULL,
	hsn_sac_snapshot VARCHAR(32) NOT NULL,
	unit_snapshot VARCHAR(24) NOT NULL,
	quantity NUMERIC(12, 3) NOT NULL,
	unit_price NUMERIC(12, 2) NOT NULL,
	discount_type VARCHAR(16) NOT NULL,
	discount_value NUMERIC(12, 2) NOT NULL,
	discount_amount NUMERIC(12, 2) NOT NULL,
	taxable_value NUMERIC(12, 2) NOT NULL,
	gst_rate NUMERIC(5, 2) NOT NULL,
	cgst_amount NUMERIC(12, 2) NOT NULL,
	sgst_amount NUMERIC(12, 2) NOT NULL,
	igst_amount NUMERIC(12, 2) NOT NULL,
	line_total NUMERIC(12, 2) NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(invoice_id) REFERENCES invoices (id) ON DELETE CASCADE,
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE SET NULL
);


CREATE TABLE payments (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	invoice_id INTEGER NOT NULL,
	customer_id INTEGER NOT NULL,
	recorded_by_user_id INTEGER,
	amount NUMERIC(12, 2) NOT NULL,
	payment_method VARCHAR(24) NOT NULL,
	reference_number VARCHAR(80) NOT NULL,
	notes TEXT NOT NULL,
	paid_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(invoice_id) REFERENCES invoices (id) ON DELETE CASCADE,
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT,
	FOREIGN KEY(recorded_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE return_exchanges (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	return_id VARCHAR(40) NOT NULL,
	exchange_id VARCHAR(40),
	invoice_id INTEGER NOT NULL,
	customer_id INTEGER NOT NULL,
	record_type VARCHAR(20) NOT NULL,
	reason VARCHAR(50) NOT NULL,
	status VARCHAR(20) NOT NULL,
	returned_amount NUMERIC(12, 2) NOT NULL,
	exchange_amount NUMERIC(12, 2) NOT NULL,
	additional_payment NUMERIC(12, 2) NOT NULL,
	refund_amount NUMERIC(12, 2) NOT NULL,
	refund_method VARCHAR(30) NOT NULL,
	notes TEXT NOT NULL,
	created_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_return_exchange_shop_return UNIQUE (shop_id, return_id),
	CONSTRAINT uq_return_exchange_shop_exchange UNIQUE (shop_id, exchange_id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(invoice_id) REFERENCES invoices (id) ON DELETE RESTRICT,
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE warranties (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	warranty_id VARCHAR(40) NOT NULL,
	customer_id INTEGER NOT NULL,
	product_id INTEGER NOT NULL,
	invoice_id INTEGER,
	customer_name VARCHAR(150) NOT NULL,
	mobile_number VARCHAR(20) NOT NULL,
	product_name VARCHAR(160) NOT NULL,
	serial_number VARCHAR(100) NOT NULL,
	invoice_number VARCHAR(40) NOT NULL,
	purchase_date DATE NOT NULL,
	warranty_start_date DATE NOT NULL,
	warranty_expiry_date DATE NOT NULL,
	status VARCHAR(30) NOT NULL,
	notes TEXT NOT NULL,
	created_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_warranties_shop_warranty_id UNIQUE (shop_id, warranty_id),
	CONSTRAINT uq_warranties_shop_serial UNIQUE (shop_id, serial_number),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(customer_id) REFERENCES customers (id) ON DELETE RESTRICT,
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE RESTRICT,
	FOREIGN KEY(invoice_id) REFERENCES invoices (id) ON DELETE SET NULL,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE return_exchange_items (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	record_id INTEGER NOT NULL,
	invoice_item_id INTEGER NOT NULL,
	product_id INTEGER NOT NULL,
	quantity NUMERIC(12, 3) NOT NULL,
	condition VARCHAR(30) NOT NULL,
	unit_price NUMERIC(12, 2) NOT NULL,
	returned_amount NUMERIC(12, 2) NOT NULL,
	exchange_product_id INTEGER,
	exchange_quantity NUMERIC(12, 3) NOT NULL,
	exchange_unit_price NUMERIC(12, 2) NOT NULL,
	exchange_amount NUMERIC(12, 2) NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(record_id) REFERENCES return_exchanges (id) ON DELETE CASCADE,
	FOREIGN KEY(invoice_item_id) REFERENCES invoice_items (id) ON DELETE RESTRICT,
	FOREIGN KEY(product_id) REFERENCES products (id) ON DELETE RESTRICT,
	FOREIGN KEY(exchange_product_id) REFERENCES products (id) ON DELETE RESTRICT
);


CREATE TABLE warranty_renewals (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	warranty_id INTEGER NOT NULL,
	renewal_date DATE NOT NULL,
	renewed_from DATE NOT NULL,
	renewed_to DATE NOT NULL,
	renewal_amount NUMERIC(12, 2) NOT NULL,
	notes TEXT NOT NULL,
	created_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(warranty_id) REFERENCES warranties (id) ON DELETE CASCADE,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);


CREATE TABLE warranty_services (
	id SERIAL NOT NULL,
	shop_id INTEGER NOT NULL,
	warranty_id INTEGER NOT NULL,
	service_date DATE NOT NULL,
	issue_description TEXT NOT NULL,
	action_taken TEXT NOT NULL,
	service_status VARCHAR(30) NOT NULL,
	service_cost NUMERIC(12, 2) NOT NULL,
	notes TEXT NOT NULL,
	created_by_user_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(shop_id) REFERENCES shops (id) ON DELETE CASCADE,
	FOREIGN KEY(warranty_id) REFERENCES warranties (id) ON DELETE CASCADE,
	FOREIGN KEY(created_by_user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_otp_challenges_mobile ON otp_challenges (mobile);
CREATE INDEX ix_otp_mobile_purpose ON otp_challenges (mobile, purpose);
CREATE UNIQUE INDEX ix_pending_registrations_mobile ON pending_registrations (mobile);
CREATE INDEX ix_shops_email ON shops (email);
CREATE INDEX ix_backup_snapshots_shop_id ON backup_snapshots (shop_id);
CREATE INDEX ix_backup_snapshots_created_at ON backup_snapshots (created_at);
CREATE INDEX ix_categories_shop_id ON categories (shop_id);
CREATE INDEX ix_customers_shop_phone ON customers (shop_id, phone);
CREATE INDEX ix_customers_financial_year ON customers (financial_year);
CREATE INDEX ix_customers_shop_id ON customers (shop_id);
CREATE INDEX ix_customers_shop_name ON customers (shop_id, name);
CREATE INDEX ix_expense_categories_shop_id ON expense_categories (shop_id);
CREATE INDEX ix_integration_states_shop_status ON integration_states (shop_id, status);
CREATE INDEX ix_integration_states_shop_id ON integration_states (shop_id);
CREATE INDEX ix_karigars_shop_id ON karigars (shop_id);
CREATE INDEX ix_karigars_shop_status ON karigars (shop_id, status);
CREATE INDEX ix_karigars_shop_name ON karigars (shop_id, name);
CREATE INDEX ix_karigars_status ON karigars (status);
CREATE UNIQUE INDEX ix_shop_settings_shop_id ON shop_settings (shop_id);
CREATE INDEX ix_staff_employees_shop_name ON staff_employees (shop_id, name);
CREATE INDEX ix_staff_employees_shop_status ON staff_employees (shop_id, status);
CREATE INDEX ix_staff_employees_employee_id ON staff_employees (employee_id);
CREATE INDEX ix_staff_employees_shop_id ON staff_employees (shop_id);
CREATE INDEX ix_staff_employees_status ON staff_employees (status);
CREATE INDEX ix_staff_holidays_holiday_date ON staff_holidays (holiday_date);
CREATE INDEX ix_staff_holidays_shop_id ON staff_holidays (shop_id);
CREATE INDEX ix_staff_holidays_shop_date ON staff_holidays (shop_id, holiday_date);
CREATE INDEX ix_suppliers_shop_name ON suppliers (shop_id, name);
CREATE INDEX ix_suppliers_status ON suppliers (status);
CREATE INDEX ix_suppliers_shop_id ON suppliers (shop_id);
CREATE INDEX ix_users_shop_id ON users (shop_id);
CREATE INDEX ix_users_email ON users (email);
CREATE INDEX ix_users_shop_role ON users (shop_id, role);
CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);
CREATE INDEX ix_audit_logs_shop_id ON audit_logs (shop_id);
CREATE INDEX ix_audit_logs_user_id ON audit_logs (user_id);
CREATE INDEX ix_audit_logs_action ON audit_logs (action);
CREATE INDEX ix_bank_transactions_shop_date ON bank_transactions (shop_id, transaction_date);
CREATE INDEX ix_bank_transactions_transaction_date ON bank_transactions (transaction_date);
CREATE INDEX ix_bank_transactions_shop_id ON bank_transactions (shop_id);
CREATE INDEX ix_cash_registers_shop_id ON cash_registers (shop_id);
CREATE INDEX ix_cash_registers_register_date ON cash_registers (register_date);
CREATE INDEX ix_coupon_offers_offer_id ON coupon_offers (offer_id);
CREATE INDEX ix_coupon_offers_coupon_code ON coupon_offers (coupon_code);
CREATE INDEX ix_coupon_offers_shop_id ON coupon_offers (shop_id);
CREATE INDEX ix_coupon_offers_shop_status ON coupon_offers (shop_id, is_active, end_date);
CREATE INDEX ix_coupon_offers_is_active ON coupon_offers (is_active);
CREATE INDEX ix_customer_ledger_statements_customer_id ON customer_ledger_statements (customer_id);
CREATE INDEX ix_customer_ledger_statements_shop_id ON customer_ledger_statements (shop_id);
CREATE UNIQUE INDEX ix_email_verification_tokens_token ON email_verification_tokens (token);
CREATE INDEX ix_email_verification_tokens_user ON email_verification_tokens (user_id);
CREATE INDEX ix_expenses_shop_date ON expenses (shop_id, expense_date);
CREATE INDEX ix_expenses_shop_status ON expenses (shop_id, status);
CREATE INDEX ix_expenses_shop_id ON expenses (shop_id);
CREATE INDEX ix_expenses_status ON expenses (status);
CREATE INDEX ix_expenses_category_id ON expenses (category_id);
CREATE INDEX ix_karigar_salary_shop_period ON karigar_salaries (shop_id, salary_year, salary_month);
CREATE INDEX ix_karigar_salaries_shop_id ON karigar_salaries (shop_id);
CREATE INDEX ix_karigar_salaries_karigar_id ON karigar_salaries (karigar_id);
CREATE UNIQUE INDEX ix_password_reset_tokens_token ON password_reset_tokens (token);
CREATE INDEX ix_password_reset_tokens_user_id ON password_reset_tokens (user_id);
CREATE INDEX ix_products_shop_id ON products (shop_id);
CREATE INDEX ix_products_shop_barcode ON products (shop_id, barcode);
CREATE INDEX ix_products_category_id ON products (category_id);
CREATE INDEX ix_products_shop_name ON products (shop_id, name);
CREATE INDEX ix_purchase_invoices_shop_status ON purchase_invoices (shop_id, status);
CREATE INDEX ix_purchase_invoices_shop_date ON purchase_invoices (shop_id, purchase_date);
CREATE INDEX ix_purchase_invoices_status ON purchase_invoices (status);
CREATE INDEX ix_purchase_invoices_supplier_id ON purchase_invoices (supplier_id);
CREATE INDEX ix_purchase_invoices_shop_id ON purchase_invoices (shop_id);
CREATE INDEX ix_staff_attendance_employee_id ON staff_attendance (employee_id);
CREATE INDEX ix_staff_attendance_shop_id ON staff_attendance (shop_id);
CREATE INDEX ix_staff_attendance_shop_date ON staff_attendance (shop_id, attendance_date);
CREATE INDEX ix_staff_attendance_attendance_date ON staff_attendance (attendance_date);
CREATE INDEX ix_staff_leave_requests_employee_id ON staff_leave_requests (employee_id);
CREATE INDEX ix_staff_leave_requests_shop_id ON staff_leave_requests (shop_id);
CREATE INDEX ix_staff_leave_requests_status ON staff_leave_requests (status);
CREATE INDEX ix_staff_leave_shop_dates ON staff_leave_requests (shop_id, start_date, end_date);
CREATE INDEX ix_staff_salary_payments_shop_id ON staff_salary_payments (shop_id);
CREATE INDEX ix_staff_salary_shop_period ON staff_salary_payments (shop_id, salary_year, salary_month);
CREATE INDEX ix_staff_salary_payments_employee_id ON staff_salary_payments (employee_id);
CREATE UNIQUE INDEX ix_user_sessions_session_id ON user_sessions (session_id);
CREATE INDEX ix_user_sessions_user_id ON user_sessions (user_id);
CREATE INDEX ix_invoices_shop_id ON invoices (shop_id);
CREATE INDEX ix_invoices_shop_status ON invoices (shop_id, status, payment_status);
CREATE INDEX ix_invoices_created_by_user_id ON invoices (created_by_user_id);
CREATE INDEX ix_invoices_financial_year ON invoices (financial_year);
CREATE INDEX ix_invoices_shop_date ON invoices (shop_id, invoice_date);
CREATE INDEX ix_invoices_coupon_offer_id ON invoices (coupon_offer_id);
CREATE INDEX ix_invoices_customer_id ON invoices (customer_id);
CREATE INDEX ix_karigar_tx_shop_karigar ON karigar_transactions (shop_id, karigar_id);
CREATE INDEX ix_karigar_transactions_shop_id ON karigar_transactions (shop_id);
CREATE INDEX ix_karigar_transactions_salary_id ON karigar_transactions (salary_id);
CREATE INDEX ix_karigar_transactions_transaction_date ON karigar_transactions (transaction_date);
CREATE INDEX ix_karigar_tx_shop_date ON karigar_transactions (shop_id, transaction_date);
CREATE INDEX ix_karigar_transactions_transaction_type ON karigar_transactions (transaction_type);
CREATE INDEX ix_karigar_transactions_karigar_id ON karigar_transactions (karigar_id);
CREATE INDEX ix_product_expiry_records_expiry_date ON product_expiry_records (expiry_date);
CREATE INDEX ix_product_expiry_shop_product ON product_expiry_records (shop_id, product_id);
CREATE INDEX ix_product_expiry_records_status ON product_expiry_records (status);
CREATE INDEX ix_product_expiry_records_product_id ON product_expiry_records (product_id);
CREATE INDEX ix_product_expiry_shop_date ON product_expiry_records (shop_id, expiry_date);
CREATE INDEX ix_product_expiry_records_shop_id ON product_expiry_records (shop_id);
CREATE INDEX ix_product_price_history_product_id ON product_price_history (product_id);
CREATE INDEX ix_product_price_history_shop_id ON product_price_history (shop_id);
CREATE INDEX ix_product_price_history_shop_product ON product_price_history (shop_id, product_id);
CREATE INDEX ix_purchase_items_product_id ON purchase_items (product_id);
CREATE INDEX ix_purchase_items_purchase_invoice_id ON purchase_items (purchase_invoice_id);
CREATE INDEX ix_purchase_items_shop_id ON purchase_items (shop_id);
CREATE INDEX ix_purchase_items_shop_invoice ON purchase_items (shop_id, purchase_invoice_id);
CREATE INDEX ix_stock_transactions_created_at ON stock_transactions (created_at);
CREATE INDEX ix_stock_transactions_shop_date ON stock_transactions (shop_id, created_at);
CREATE INDEX ix_stock_transactions_product_id ON stock_transactions (product_id);
CREATE INDEX ix_stock_transactions_shop_product ON stock_transactions (shop_id, product_id);
CREATE INDEX ix_stock_transactions_shop_id ON stock_transactions (shop_id);
CREATE INDEX ix_supplier_ledgers_purchase_invoice_id ON supplier_ledgers (purchase_invoice_id);
CREATE INDEX ix_supplier_ledgers_transaction_date ON supplier_ledgers (transaction_date);
CREATE INDEX ix_supplier_ledgers_shop_supplier ON supplier_ledgers (shop_id, supplier_id);
CREATE INDEX ix_supplier_ledgers_supplier_id ON supplier_ledgers (supplier_id);
CREATE INDEX ix_supplier_ledgers_shop_id ON supplier_ledgers (shop_id);
CREATE INDEX ix_supplier_payments_shop_id ON supplier_payments (shop_id);
CREATE INDEX ix_supplier_payments_shop_supplier ON supplier_payments (shop_id, supplier_id);
CREATE INDEX ix_supplier_payments_purchase_invoice_id ON supplier_payments (purchase_invoice_id);
CREATE INDEX ix_supplier_payments_supplier_id ON supplier_payments (supplier_id);
CREATE INDEX ix_cashbook_transactions_transaction_date ON cashbook_transactions (transaction_date);
CREATE INDEX ix_cashbook_transactions_shop_id ON cashbook_transactions (shop_id);
CREATE INDEX ix_cashbook_shop_date ON cashbook_transactions (shop_id, transaction_date);
CREATE INDEX ix_coupon_usages_shop_customer ON coupon_usages (shop_id, customer_id);
CREATE INDEX ix_coupon_usages_shop_id ON coupon_usages (shop_id);
CREATE INDEX ix_coupon_usages_customer_id ON coupon_usages (customer_id);
CREATE INDEX ix_coupon_usages_invoice_id ON coupon_usages (invoice_id);
CREATE INDEX ix_coupon_usages_shop_offer ON coupon_usages (shop_id, offer_id);
CREATE INDEX ix_coupon_usages_offer_id ON coupon_usages (offer_id);
CREATE INDEX ix_customer_ledgers_shop_invoice ON customer_ledgers (shop_id, invoice_id);
CREATE INDEX ix_customer_ledgers_ledger_id ON customer_ledgers (ledger_id);
CREATE INDEX ix_customer_ledgers_shop_customer_date ON customer_ledgers (shop_id, customer_id, transaction_date);
CREATE INDEX ix_customer_ledgers_customer_id ON customer_ledgers (customer_id);
CREATE INDEX ix_customer_ledgers_invoice_id ON customer_ledgers (invoice_id);
CREATE INDEX ix_customer_ledgers_shop_id ON customer_ledgers (shop_id);
CREATE INDEX ix_customer_ledgers_transaction_date ON customer_ledgers (transaction_date);
CREATE INDEX ix_invoice_items_product_id ON invoice_items (product_id);
CREATE INDEX ix_invoice_items_invoice_id ON invoice_items (invoice_id);
CREATE INDEX ix_invoice_items_shop_id ON invoice_items (shop_id);
CREATE INDEX ix_payments_paid_at ON payments (paid_at);
CREATE INDEX ix_payments_invoice_id ON payments (invoice_id);
CREATE INDEX ix_payments_shop_id ON payments (shop_id);
CREATE INDEX ix_payments_customer_id ON payments (customer_id);
CREATE INDEX ix_return_exchange_shop_date ON return_exchanges (shop_id, created_at);
CREATE INDEX ix_return_exchanges_customer_id ON return_exchanges (customer_id);
CREATE INDEX ix_return_exchange_shop_type ON return_exchanges (shop_id, record_type);
CREATE INDEX ix_return_exchanges_return_id ON return_exchanges (return_id);
CREATE INDEX ix_return_exchanges_invoice_id ON return_exchanges (invoice_id);
CREATE INDEX ix_return_exchanges_shop_id ON return_exchanges (shop_id);
CREATE INDEX ix_return_exchanges_exchange_id ON return_exchanges (exchange_id);
CREATE INDEX ix_return_exchanges_status ON return_exchanges (status);
CREATE INDEX ix_warranties_customer_id ON warranties (customer_id);
CREATE INDEX ix_warranties_warranty_id ON warranties (warranty_id);
CREATE INDEX ix_warranties_status ON warranties (status);
CREATE INDEX ix_warranties_shop_expiry ON warranties (shop_id, warranty_expiry_date);
CREATE INDEX ix_warranties_shop_id ON warranties (shop_id);
CREATE INDEX ix_warranties_invoice_id ON warranties (invoice_id);
CREATE INDEX ix_warranties_serial_number ON warranties (serial_number);
CREATE INDEX ix_warranties_shop_status ON warranties (shop_id, status);
CREATE INDEX ix_warranties_warranty_expiry_date ON warranties (warranty_expiry_date);
CREATE INDEX ix_warranties_product_id ON warranties (product_id);
CREATE INDEX ix_return_exchange_items_record ON return_exchange_items (record_id, product_id);
CREATE INDEX ix_return_exchange_items_record_id ON return_exchange_items (record_id);
CREATE INDEX ix_return_exchange_items_shop_id ON return_exchange_items (shop_id);
CREATE INDEX ix_return_exchange_items_exchange_product_id ON return_exchange_items (exchange_product_id);
CREATE INDEX ix_return_exchange_items_invoice_item_id ON return_exchange_items (invoice_item_id);
CREATE INDEX ix_return_exchange_items_product_id ON return_exchange_items (product_id);
CREATE INDEX ix_warranty_renewals_shop_warranty ON warranty_renewals (shop_id, warranty_id);
CREATE INDEX ix_warranty_renewals_warranty_id ON warranty_renewals (warranty_id);
CREATE INDEX ix_warranty_renewals_shop_id ON warranty_renewals (shop_id);
CREATE INDEX ix_warranty_services_shop_id ON warranty_services (shop_id);
CREATE INDEX ix_warranty_services_shop_warranty ON warranty_services (shop_id, warranty_id);
CREATE INDEX ix_warranty_services_warranty_id ON warranty_services (warranty_id);
COMMIT;
