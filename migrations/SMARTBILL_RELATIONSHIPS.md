# SmartBill Database Relationships

```mermaid
erDiagram
  SHOPS ||--o{ USERS : contains
  SHOPS ||--o| SHOP_SETTINGS : has
  SHOPS ||--o{ CUSTOMERS : contains
  SHOPS ||--o{ PRODUCTS : contains
  SHOPS ||--o{ SUPPLIERS : contains
  SHOPS ||--o{ EXPENSE_CATEGORIES : contains
  SHOPS ||--o{ STAFF_EMPLOYEES : employs

  CUSTOMERS ||--o{ INVOICES : purchases
  INVOICES ||--o{ INVOICE_ITEMS : contains
  INVOICES ||--o{ PAYMENTS : receives
  INVOICES ||--o{ CUSTOMER_LEDGERS : has
  INVOICES ||--o{ COUPON_USAGES : applies
  INVOICES ||--o{ WARRANTIES : generates
  INVOICES ||--o{ RETURN_EXCHANGES : returned_by

  PRODUCTS ||--o{ INVOICE_ITEMS : sold_as
  PRODUCTS ||--o{ STOCK_TRANSACTIONS : history
  PRODUCTS ||--o{ PRODUCT_EXPIRY_RECORDS : expiry
  PRODUCTS ||--o{ PRODUCT_PRICE_HISTORY : prices
  PRODUCTS ||--o{ WARRANTIES : covered

  SUPPLIERS ||--o{ PURCHASE_INVOICES : supplies
  PURCHASE_INVOICES ||--o{ PURCHASE_ITEMS : contains
  SUPPLIERS ||--o{ SUPPLIER_PAYMENTS : paid
  SUPPLIERS ||--o{ SUPPLIER_LEDGERS : balance

  EXPENSE_CATEGORIES ||--o{ EXPENSES : groups
  EXPENSES ||--o{ CASHBOOK_TRANSACTIONS : records
  CASH_REGISTERS ||--o{ CASHBOOK_TRANSACTIONS : daily_register

  STAFF_EMPLOYEES ||--o{ STAFF_ATTENDANCE : attendance
  STAFF_EMPLOYEES ||--o{ STAFF_LEAVE_REQUESTS : leave
  STAFF_EMPLOYEES ||--o{ STAFF_SALARY_PAYMENTS : salary

  KARIGARS ||--o{ KARIGAR_TRANSACTIONS : ledger
  KARIGARS ||--o{ KARIGAR_SALARIES : salary

  WARRANTIES ||--o{ WARRANTY_RENEWALS : renews
  WARRANTIES ||--o{ WARRANTY_SERVICES : services

  RETURN_EXCHANGES ||--o{ RETURN_EXCHANGE_ITEMS : contains
```

## Core Table Groups

- Account/security: `shops`, `users`, `pending_registrations`, `otp_challenges`,
  `user_sessions`, `password_reset_tokens`, `audit_logs`, `shop_sync_state`,
  `backup_snapshots`
- Catalog: `categories`, `products`, `stock_transactions`,
  `product_price_history`, `product_expiry_records`
- Customer/billing: `customers`, `invoices`, `invoice_items`, `payments`,
  `customer_ledgers`, `customer_ledger_statements`
- Purchase/supplier: `suppliers`, `purchase_invoices`, `purchase_items`,
  `supplier_payments`, `supplier_ledgers`
- Expenses/cashbook: `expense_categories`, `expenses`, `cash_registers`,
  `cashbook_transactions`, `bank_transactions`
- Offers/warranty/returns: `coupon_offers`, `coupon_usages`, `warranties`,
  `warranty_renewals`, `warranty_services`, `return_exchanges`,
  `return_exchange_items`
- Workforce: `staff_employees`, `staff_attendance`, `staff_holidays`,
  `staff_leave_requests`, `staff_salary_payments`, `karigars`,
  `karigar_transactions`, `karigar_salaries`

## Generated PostgreSQL Table List

`audit_logs`, `backup_snapshots`, `bank_transactions`, `cash_registers`,
`cashbook_transactions`, `categories`, `coupon_offers`, `coupon_usages`,
`customer_ledger_statements`, `customer_ledgers`, `customers`,
`expense_categories`, `expenses`, `invoice_items`, `invoices`,
`karigar_salaries`, `karigar_transactions`, `karigars`, `otp_challenges`,
`password_reset_tokens`, `payments`, `pending_registrations`,
`product_expiry_records`, `product_price_history`, `products`,
`purchase_invoices`, `purchase_items`, `return_exchange_items`,
`return_exchanges`, `shop_settings`, `shop_sync_state`, `shops`,
`staff_attendance`, `staff_employees`, `staff_holidays`,
`staff_leave_requests`, `staff_salary_payments`, `stock_transactions`,
`supplier_ledgers`, `supplier_payments`, `suppliers`, `user_sessions`,
`users`, `warranties`, `warranty_renewals`, `warranty_services`.

The generated PostgreSQL schema also includes `integration_states` for
owner-visible API connection status and `email_verification_tokens` for
server-side email verification.
