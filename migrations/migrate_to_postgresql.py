"""Safely copy an existing SmartBill database into an empty PostgreSQL database."""

import argparse
import os
import sys
from pathlib import Path

from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from extensions import db
import models  # noqa: F401


def _normalize_postgres_url(url: str) -> str:
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+psycopg://", 1)
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+psycopg://", 1)
    return url


def migrate(source_url: str, target_url: str) -> dict:
    target_url = _normalize_postgres_url(target_url)
    target_engine = create_engine(target_url)
    if target_engine.dialect.name != "postgresql":
        raise ValueError("The target database must be PostgreSQL/Supabase.")

    source_engine = create_engine(source_url)
    db.metadata.create_all(target_engine)

    with target_engine.begin() as target_conn:
        for table in db.metadata.sorted_tables:
            row = target_conn.execute(select(table).limit(1)).first()
            if row is not None:
                raise RuntimeError(
                    f"Target is not empty: table {table.name} already contains rows."
                )

    copied = {}
    with source_engine.connect() as source_conn, target_engine.begin() as target_conn:
        for table in db.metadata.sorted_tables:
            rows = source_conn.execute(select(table)).mappings().all()
            if rows:
                target_conn.execute(table.insert(), [dict(row) for row in rows])
            copied[table.name] = len(rows)

        for table in db.metadata.sorted_tables:
            if "id" not in table.c:
                continue
            max_id = target_conn.execute(
                select(table.c.id).order_by(table.c.id.desc()).limit(1)
            ).scalar_one_or_none()
            if max_id is not None:
                target_conn.execute(
                    text(
                        "SELECT setval(pg_get_serial_sequence(:table_name, 'id'), "
                        ":max_id, true)"
                    ),
                    {"table_name": table.name, "max_id": int(max_id)},
                )

    with source_engine.connect() as source_conn, target_engine.connect() as target_conn:
        for table in db.metadata.sorted_tables:
            source_count = source_conn.execute(select(table)).all()
            target_count = target_conn.execute(select(table)).all()
            if len(source_count) != len(target_count):
                raise RuntimeError(
                    f"Verification failed for {table.name}: "
                    f"source={len(source_count)}, target={len(target_count)}"
                )

    return copied


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", default=os.getenv("SOURCE_DATABASE_URL", ""))
    parser.add_argument("--target", default=os.getenv("DATABASE_URL", ""))
    parser.add_argument(
        "--confirm-empty-target",
        action="store_true",
        help="Confirm that the target PostgreSQL database is empty.",
    )
    args = parser.parse_args()

    if not args.source or not args.target:
        parser.error("Set SOURCE_DATABASE_URL and DATABASE_URL or pass --source and --target.")
    if not args.confirm_empty_target:
        parser.error("Refusing to migrate without --confirm-empty-target.")

    target_url = make_url(_normalize_postgres_url(args.target))
    if target_url.drivername not in ("postgresql+psycopg", "postgresql"):
        parser.error("Target must be PostgreSQL/Supabase.")

    copied = migrate(args.source, args.target)
    print("Migration completed.")
    for table_name, count in copied.items():
        print(f"{table_name}: {count}")


if __name__ == "__main__":
    main()
