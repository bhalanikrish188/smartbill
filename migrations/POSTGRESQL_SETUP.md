# SmartBill PostgreSQL / Supabase Setup

## 1. Create the Supabase Database

Create a Supabase project and use the database connection string from the project
settings. Prefer the transaction pooler URL for a web application:

```text
postgresql://postgres.<project-ref>:<password>@aws-0-<region>.pooler.supabase.com:6543/postgres?sslmode=require
```

Do not place the password in source control. Store it in the deployment secret
manager and set `DATABASE_URL`.

## 2. Apply the Schema

Run the generated schema as a migration/admin database role:

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/schema_postgresql.sql
```

The schema is generated from the current SQLAlchemy metadata:

```bash
python migrations/generate_postgresql_schema.py
```

The generated schema contains all current SmartBill tables, including
`integration_states`, `email_verification_tokens`, supplier/purchase,
expense/cashbook, stock history, and expiry records.

## 3. Apply Row-Level Tenant Isolation

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/rls_postgresql.sql
```

The RLS migration creates a `smartbill_app` role and policies for every
shop-scoped table. The application sets transaction-local
`app.current_shop_id` for authenticated requests.

The `smartbill_app` role is created with `NOLOGIN`. Create a login credential
outside source control:

```sql
ALTER ROLE smartbill_app LOGIN PASSWORD '<secret-from-secret-manager>';
```

Then use a database URL for `smartbill_app` in the application:

```text
postgresql://smartbill_app:<password>@.../postgres?sslmode=require
```

Do not use a Supabase service-role key in browser/frontend code.

## 4. Configure the Application

```text
APP_ENV=production
USE_SQLITE_FALLBACK=false
DATABASE_URL=postgresql://smartbill_app:<password>@.../postgres?sslmode=require
```

The app normalizes `postgresql://` and `postgres://` to the psycopg v3 driver.

## 5. Existing Database Migration

Take a verified database backup before migration. The migration tool refuses to
copy into a target that already contains rows:

```bash
SOURCE_DATABASE_URL='mysql+pymysql://...' \
DATABASE_URL='postgresql://...' \
python migrations/migrate_to_postgresql.py --confirm-empty-target
```

It creates the target tables, copies rows in dependency order, verifies row
counts, and advances PostgreSQL serial sequences. It does not overwrite existing
target rows.

After migration:

1. Apply `rls_postgresql.sql`.
2. Run the test suite against a staging PostgreSQL database.
3. Compare table counts and critical financial totals.
4. Switch the application URL only after staging verification.

## 6. Backup and Restore

The application creates encrypted JSON shop backups. For a full PostgreSQL
database backup, use a migration/admin role:

```bash
pg_dump "$DATABASE_URL" --format=custom --file=smartbill_backup.dump
```

Restore only into a confirmed recovery database:

```bash
pg_restore --clean --if-exists --dbname="$RECOVERY_DATABASE_URL" smartbill_backup.dump
```

Never restore over production without a recorded confirmation and a verified
pre-restoration backup.

## 7. RLS Context

The app sets `app.current_shop_id` transaction-locally. The authentication
function `smartbill_set_auth_context(session_id)` sets the context from a valid
server session before user queries.

The RLS migration intentionally excludes:

- `shops` (registration/bootstrap)
- `pending_registrations`
- `otp_challenges`
- `password_reset_tokens`
- `user_sessions`

Those tables are protected by application-level authentication and are not
shop-scoped business records.
