-- SmartBill PostgreSQL row-level tenant isolation.
-- Run after schema_postgresql.sql.
BEGIN;
CREATE SCHEMA IF NOT EXISTS public;
SET search_path TO public;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'smartbill_app') THEN
        EXECUTE 'CREATE ROLE smartbill_app NOLOGIN';
    END IF;
END
$$;

GRANT USAGE ON SCHEMA public TO smartbill_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO smartbill_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO smartbill_app;

CREATE OR REPLACE FUNCTION smartbill_current_shop_id()
RETURNS integer
LANGUAGE sql
STABLE
SET search_path = ''
AS $$
    SELECT NULLIF(current_setting('app.current_shop_id', true), '')::integer;
$$;

CREATE OR REPLACE FUNCTION smartbill_set_auth_context(p_session_id text)
RETURNS integer
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    v_shop_id integer;
BEGIN
    SELECT u.shop_id
      INTO v_shop_id
      FROM public.user_sessions s
      JOIN public.users u ON u.id = s.user_id
     WHERE s.session_id = p_session_id
       AND s.revoked_at IS NULL
       AND s.expires_at > now()
     LIMIT 1;
    IF v_shop_id IS NULL THEN
        RETURN NULL;
    END IF;
    PERFORM set_config('app.current_shop_id', v_shop_id::text, true);
    RETURN v_shop_id;
END;
$$;

GRANT EXECUTE ON FUNCTION smartbill_current_shop_id() TO smartbill_app;
GRANT EXECUTE ON FUNCTION smartbill_set_auth_context(text) TO smartbill_app;

ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.audit_logs;
CREATE POLICY smartbill_tenant_isolation ON public.audit_logs
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.backup_snapshots ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.backup_snapshots FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.backup_snapshots;
CREATE POLICY smartbill_tenant_isolation ON public.backup_snapshots
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.bank_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.bank_transactions FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.bank_transactions;
CREATE POLICY smartbill_tenant_isolation ON public.bank_transactions
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.cash_registers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cash_registers FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.cash_registers;
CREATE POLICY smartbill_tenant_isolation ON public.cash_registers
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.cashbook_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cashbook_transactions FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.cashbook_transactions;
CREATE POLICY smartbill_tenant_isolation ON public.cashbook_transactions
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.categories FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.categories;
CREATE POLICY smartbill_tenant_isolation ON public.categories
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.coupon_offers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.coupon_offers FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.coupon_offers;
CREATE POLICY smartbill_tenant_isolation ON public.coupon_offers
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.coupon_usages ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.coupon_usages FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.coupon_usages;
CREATE POLICY smartbill_tenant_isolation ON public.coupon_usages
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.customer_ledger_statements ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.customer_ledger_statements FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.customer_ledger_statements;
CREATE POLICY smartbill_tenant_isolation ON public.customer_ledger_statements
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.customer_ledgers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.customer_ledgers FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.customer_ledgers;
CREATE POLICY smartbill_tenant_isolation ON public.customer_ledgers
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.customers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.customers FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.customers;
CREATE POLICY smartbill_tenant_isolation ON public.customers
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.expense_categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.expense_categories FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.expense_categories;
CREATE POLICY smartbill_tenant_isolation ON public.expense_categories
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.expenses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.expenses FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.expenses;
CREATE POLICY smartbill_tenant_isolation ON public.expenses
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.integration_states ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.integration_states FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.integration_states;
CREATE POLICY smartbill_tenant_isolation ON public.integration_states
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.invoice_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.invoice_items FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.invoice_items;
CREATE POLICY smartbill_tenant_isolation ON public.invoice_items
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.invoices FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.invoices;
CREATE POLICY smartbill_tenant_isolation ON public.invoices
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.karigar_salaries ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.karigar_salaries FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.karigar_salaries;
CREATE POLICY smartbill_tenant_isolation ON public.karigar_salaries
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.karigar_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.karigar_transactions FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.karigar_transactions;
CREATE POLICY smartbill_tenant_isolation ON public.karigar_transactions
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.karigars ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.karigars FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.karigars;
CREATE POLICY smartbill_tenant_isolation ON public.karigars
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.payments FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.payments;
CREATE POLICY smartbill_tenant_isolation ON public.payments
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.product_expiry_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.product_expiry_records FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.product_expiry_records;
CREATE POLICY smartbill_tenant_isolation ON public.product_expiry_records
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.product_price_history ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.product_price_history FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.product_price_history;
CREATE POLICY smartbill_tenant_isolation ON public.product_price_history
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.products FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.products;
CREATE POLICY smartbill_tenant_isolation ON public.products
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.purchase_invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.purchase_invoices FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.purchase_invoices;
CREATE POLICY smartbill_tenant_isolation ON public.purchase_invoices
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.purchase_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.purchase_items FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.purchase_items;
CREATE POLICY smartbill_tenant_isolation ON public.purchase_items
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.return_exchange_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.return_exchange_items FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.return_exchange_items;
CREATE POLICY smartbill_tenant_isolation ON public.return_exchange_items
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.return_exchanges ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.return_exchanges FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.return_exchanges;
CREATE POLICY smartbill_tenant_isolation ON public.return_exchanges
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.shop_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shop_settings FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.shop_settings;
CREATE POLICY smartbill_tenant_isolation ON public.shop_settings
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.shop_sync_state ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.shop_sync_state FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.shop_sync_state;
CREATE POLICY smartbill_tenant_isolation ON public.shop_sync_state
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.staff_attendance ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.staff_attendance FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.staff_attendance;
CREATE POLICY smartbill_tenant_isolation ON public.staff_attendance
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.staff_employees ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.staff_employees FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.staff_employees;
CREATE POLICY smartbill_tenant_isolation ON public.staff_employees
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.staff_holidays ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.staff_holidays FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.staff_holidays;
CREATE POLICY smartbill_tenant_isolation ON public.staff_holidays
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.staff_leave_requests ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.staff_leave_requests FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.staff_leave_requests;
CREATE POLICY smartbill_tenant_isolation ON public.staff_leave_requests
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.staff_salary_payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.staff_salary_payments FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.staff_salary_payments;
CREATE POLICY smartbill_tenant_isolation ON public.staff_salary_payments
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.stock_transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.stock_transactions FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.stock_transactions;
CREATE POLICY smartbill_tenant_isolation ON public.stock_transactions
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.supplier_ledgers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.supplier_ledgers FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.supplier_ledgers;
CREATE POLICY smartbill_tenant_isolation ON public.supplier_ledgers
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.supplier_payments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.supplier_payments FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.supplier_payments;
CREATE POLICY smartbill_tenant_isolation ON public.supplier_payments
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.suppliers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.suppliers FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.suppliers;
CREATE POLICY smartbill_tenant_isolation ON public.suppliers
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.users FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.users;
CREATE POLICY smartbill_tenant_isolation ON public.users
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.warranties ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.warranties FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.warranties;
CREATE POLICY smartbill_tenant_isolation ON public.warranties
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.warranty_renewals ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.warranty_renewals FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.warranty_renewals;
CREATE POLICY smartbill_tenant_isolation ON public.warranty_renewals
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

ALTER TABLE public.warranty_services ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.warranty_services FORCE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.warranty_services;
CREATE POLICY smartbill_tenant_isolation ON public.warranty_services
    FOR ALL
    TO smartbill_app
    USING (shop_id = smartbill_current_shop_id())
    WITH CHECK (shop_id = smartbill_current_shop_id());

COMMIT;
