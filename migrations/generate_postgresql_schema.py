"""Generate PostgreSQL DDL and tenant RLS policies from SQLAlchemy metadata."""

from pathlib import Path
import sys

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from extensions import db
import models  # noqa: F401


MIGRATIONS_ROOT = Path(__file__).resolve().parent
RLS_EXCLUDED = {
    "shops",
    "pending_registrations",
    "otp_challenges",
    "password_reset_tokens",
    "user_sessions",
}


def render_schema() -> str:
    dialect = postgresql.dialect()
    lines = [
        "-- Generated from SmartBill SQLAlchemy metadata.",
        "-- Apply with: psql \"$DATABASE_URL\" -v ON_ERROR_STOP=1 -f migrations/schema_postgresql.sql",
        "BEGIN;",
        "CREATE SCHEMA IF NOT EXISTS public;",
        "SET search_path TO public;",
        "",
    ]
    for table in db.metadata.sorted_tables:
        lines.append(str(CreateTable(table).compile(dialect=dialect)).rstrip() + ";")
        lines.append("")
    for table in db.metadata.sorted_tables:
        for index in table.indexes:
            lines.append(str(CreateIndex(index).compile(dialect=dialect)).rstrip() + ";")
    lines.extend(["COMMIT;", ""])
    return "\n".join(lines)


def render_rls() -> str:
    tenant_tables = [
        table.name
        for table in db.metadata.sorted_tables
        if table.name not in RLS_EXCLUDED
        and "shop_id" in table.c
    ]
    tenant_tables.append("users")
    tenant_tables = sorted(set(tenant_tables))

    lines = [
        "-- SmartBill PostgreSQL row-level tenant isolation.",
        "-- Run after schema_postgresql.sql.",
        "BEGIN;",
        "CREATE SCHEMA IF NOT EXISTS public;",
        "SET search_path TO public;",
        "",
        "DO $$",
        "BEGIN",
        "    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'smartbill_app') THEN",
        "        EXECUTE 'CREATE ROLE smartbill_app NOLOGIN';",
        "    END IF;",
        "END",
        "$$;",
        "",
        "GRANT USAGE ON SCHEMA public TO smartbill_app;",
        "GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO smartbill_app;",
        "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO smartbill_app;",
        "",
        "CREATE OR REPLACE FUNCTION smartbill_current_shop_id()",
        "RETURNS integer",
        "LANGUAGE sql",
        "STABLE",
        "SET search_path = ''",
        "AS $$",
        "    SELECT NULLIF(current_setting('app.current_shop_id', true), '')::integer;",
        "$$;",
        "",
        "CREATE OR REPLACE FUNCTION smartbill_set_auth_context(p_session_id text)",
        "RETURNS integer",
        "LANGUAGE plpgsql",
        "SECURITY DEFINER",
        "SET search_path = ''",
        "AS $$",
        "DECLARE",
        "    v_shop_id integer;",
        "BEGIN",
        "    SELECT u.shop_id",
        "      INTO v_shop_id",
        "      FROM public.user_sessions s",
        "      JOIN public.users u ON u.id = s.user_id",
        "     WHERE s.session_id = p_session_id",
        "       AND s.revoked_at IS NULL",
        "       AND s.expires_at > now()",
        "     LIMIT 1;",
        "    IF v_shop_id IS NULL THEN",
        "        RETURN NULL;",
        "    END IF;",
        "    PERFORM set_config('app.current_shop_id', v_shop_id::text, true);",
        "    RETURN v_shop_id;",
        "END;",
        "$$;",
        "",
        "GRANT EXECUTE ON FUNCTION smartbill_current_shop_id() TO smartbill_app;",
        "GRANT EXECUTE ON FUNCTION smartbill_set_auth_context(text) TO smartbill_app;",
        "",
    ]

    for table_name in tenant_tables:
        lines.extend([
            f"ALTER TABLE public.{table_name} ENABLE ROW LEVEL SECURITY;",
            f"ALTER TABLE public.{table_name} FORCE ROW LEVEL SECURITY;",
            f"DROP POLICY IF EXISTS smartbill_tenant_isolation ON public.{table_name};",
            f"CREATE POLICY smartbill_tenant_isolation ON public.{table_name}",
            "    FOR ALL",
            "    TO smartbill_app",
            f"    USING (shop_id = smartbill_current_shop_id())",
            f"    WITH CHECK (shop_id = smartbill_current_shop_id());",
            "",
        ])

    lines.extend(["COMMIT;", ""])
    return "\n".join(lines)


if __name__ == "__main__":
    (MIGRATIONS_ROOT / "schema_postgresql.sql").write_text(render_schema(), encoding="utf-8")
    (MIGRATIONS_ROOT / "rls_postgresql.sql").write_text(render_rls(), encoding="utf-8")
