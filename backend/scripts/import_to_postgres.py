"""Import a JSON bundle into a target PostgreSQL database.

SAFETY DEFAULTS:
- Dry-run is the default (no writes).
- Real writes require --apply.
- Aborts if any target table is non-empty unless --append-missing is provided.
- Never updates or deletes existing target rows.
- Preserves primary keys and foreign-key relationships.

Usage (from backend/):
  # Dry-run (default) - NO WRITES
  .\.venv\Scripts\python.exe scripts/import_to_postgres.py --bundle ./exports/steel-export.json --target "$env:DATABASE_URL"

  # Real import (explicit) - writes only missing rows into empty target
  .\.venv\Scripts\python.exe scripts/import_to_postgres.py --bundle ./exports/steel-export.json --target "$env:DATABASE_URL" --apply

  # Append only missing rows into a non-empty target (explicit, no updates/deletes)
  .\.venv\Scripts\python.exe scripts/import_to_postgres.py --bundle ./exports/steel-export.json --target "$env:DATABASE_URL" --apply --append-missing
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import MetaData, create_engine, inspect, select, text
from sqlalchemy.exc import SQLAlchemyError

# Ensure backend/ is importable when run as `python scripts/import_to_postgres.py`.
import sys
from pathlib import Path as _Path
sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

# Import normalization helper from app.
from app.core.db import _normalize_database_url


TABLE_ORDER = [
    "users",
    "customer_profiles",
    "products",
    "warehouses",
    "inventory_batches",
    "stock_movements",
    "batch_documents",
    "quotations",
    "quotation_items",
    "orders",
    "order_items",
    "order_batch_allocations",
    "certificates",
]

EXPECTED_ENUMS = {
    "batch_status": {"OPEN", "CLOSED"},
    "movement_type": {"RECEIPT", "ISSUE", "RESERVE", "RELEASE", "DISPATCH", "ADJUSTMENT_IN", "ADJUSTMENT_OUT"},
    "quotation_status": {"REQUESTED", "QUOTED", "ACCEPTED", "REJECTED", "EXPIRED"},
    "order_status": {"CONFIRMED", "RESERVED", "DISPATCHED", "CANCELLED"},
    "allocation_status": {"RESERVED", "RELEASED", "ISSUED"},
    "user_role": {"ADMIN", "CUSTOMER"},
}


def _load_bundle(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _coerce_value(column, value: Any):
    if value is None:
        return None
    # SQLAlchemy type name is a practical cross-dialect check.
    type_name = column.type.__class__.__name__.lower()
    if type_name in {"datetime", "timestamp"} and isinstance(value, str):
        # Accept ISO format (with or without timezone).
        return datetime.fromisoformat(value.replace("Z", "+00:00")).replace(tzinfo=None)
    if type_name in {"numeric", "decimal"} and isinstance(value, str):
        return Decimal(value)
    if type_name == "integer" and isinstance(value, str) and value.strip().isdigit():
        return int(value)
    return value


def _prepare_row(table, row: dict) -> dict:
    out = {}
    for col in table.columns:
        if col.name in row:
            out[col.name] = _coerce_value(col, row[col.name])
    return out


def _get_table_counts(conn, metadata: MetaData) -> dict[str, int]:
    counts = {}
    for name in TABLE_ORDER:
        counts[name] = int(conn.execute(text(f'SELECT COUNT(*) FROM "{name}"')).scalar_one())
    return counts


def _ensure_target_schema(conn, metadata: MetaData) -> None:
    missing = [t for t in TABLE_ORDER if t not in metadata.tables]
    if missing:
        raise SystemExit(
            "Target schema is missing expected tables: "
            f"{missing}. Run `alembic upgrade head` against the target first."
        )


def _ensure_alembic_head(conn, metadata: MetaData, bundle: dict, allow_mismatch: bool = False) -> None:
    if "alembic_version" not in metadata.tables:
        raise SystemExit("Target is missing alembic_version table. Run `alembic upgrade head` first.")
    rows = conn.execute(select(metadata.tables["alembic_version"])).mappings().all()
    target_versions = [r.get("version_num") for r in rows]
    source_versions = [r.get("version_num") for r in bundle.get("meta", {}).get("alembic_version", [])]
    print(f"target_alembic_version={target_versions}")
    print(f"source_alembic_version={source_versions}")
    if not target_versions:
        raise SystemExit("Target alembic_version is empty. Run `alembic upgrade head` first.")
    if source_versions and set(target_versions) != set(source_versions):
        msg = (
            "Alembic version mismatch between source bundle and target. "
            "Migrate target to the same head before import (or pass --allow-alembic-mismatch only if you confirmed schema compatibility). "
            f"source={source_versions} target={target_versions}"
        )
        if allow_mismatch:
            print("WARNING", msg)
        else:
            raise SystemExit(msg)


def _check_enums(conn) -> None:
    dialect = conn.dialect.name
    if dialect != "postgresql":
        print(f"enum_check=skipped (dialect={dialect})")
        return
    rows = conn.execute(text("""
        select t.typname, e.enumlabel
        from pg_type t join pg_enum e on t.oid = e.enumtypid
        where t.typtype = 'e'
    """)).fetchall()
    actual: dict[str, set[str]] = {}
    for typname, label in rows:
        actual.setdefault(typname, set()).add(label)
    problems = []
    for name, expected in EXPECTED_ENUMS.items():
        got = actual.get(name)
        if got is None:
            problems.append(f"missing enum type {name}")
            continue
        missing = expected - got
        if missing:
            problems.append(f"enum {name} missing values {sorted(missing)}")
    if problems:
        raise SystemExit("Enum check failed: " + "; ".join(problems))
    print("enum_check=ok")


def _existing_ids(conn, table) -> set:
    pk_cols = list(table.primary_key.columns)
    if not pk_cols:
        return set()
    rows = conn.execute(select(*pk_cols)).all()
    if len(pk_cols) == 1:
        return {r[0] for r in rows}
    return {tuple(r) for r in rows}


def _verify_relationships(conn, metadata: MetaData) -> list[str]:
    problems = []
    for table_name in TABLE_ORDER:
        table = metadata.tables[table_name]
        for fk in table.foreign_keys:
            src_col = fk.parent.name
            tgt_table = fk.column.table.name
            tgt_col = fk.column.name
            q = text(
                f'SELECT COUNT(*) FROM "{table_name}" s '
                f'LEFT JOIN "{tgt_table}" t ON s."{src_col}" = t."{tgt_col}" '
                f'WHERE s."{src_col}" IS NOT NULL AND t."{tgt_col}" IS NULL'
            )
            bad = int(conn.execute(q).scalar_one())
            if bad:
                problems.append(f"{table_name}.{src_col} -> {tgt_table}.{tgt_col} has {bad} orphan(s)")
    return problems


def _reset_sequences(conn, metadata: MetaData) -> list[str]:
    if conn.dialect.name != "postgresql":
        return ["sequence_reset=skipped (non-postgresql)"]
    messages = []
    for table_name in TABLE_ORDER:
        table = metadata.tables[table_name]
        pk_cols = list(table.primary_key.columns)
        if len(pk_cols) != 1:
            continue
        pk = pk_cols[0].name
        seq_row = conn.execute(text("SELECT pg_get_serial_sequence(:t, :c)"), {"t": table_name, "c": pk}).scalar_one()
        if not seq_row:
            continue
        max_id = conn.execute(text(f'SELECT MAX("{pk}") FROM "{table_name}"')).scalar_one()
        if max_id is None:
            continue
        # setval to max_id so nextval returns max_id+1
        conn.execute(text("SELECT setval(:seq, :val, true)"), {"seq": seq_row, "val": int(max_id)})
        messages.append(f"{table_name}.{pk} -> {seq_row}={max_id}")
    return messages


def main() -> None:
    parser = argparse.ArgumentParser(description="Import exported SQLite bundle into PostgreSQL (dry-run by default).")
    parser.add_argument("--bundle", required=True, help="Path to JSON export bundle")
    parser.add_argument("--target", default=os.getenv("DATABASE_URL"), help="Target database URL (default: env DATABASE_URL)")
    parser.add_argument("--apply", action="store_true", help="Actually write to target. Without this flag, dry-run only.")
    parser.add_argument("--append-missing", action="store_true", help="Allow inserting only missing PK rows into a non-empty target. Never updates/deletes.")
    parser.add_argument("--confirm-target", default=None, help="Safety check: required substring that must appear in target URL when --apply is used")
    parser.add_argument("--allow-alembic-mismatch", action="store_true", help="Allow source/target alembic version mismatch (only when schema compatibility is confirmed)")
    args = parser.parse_args()

    if not args.target:
        raise SystemExit("Target database URL is required (--target or DATABASE_URL env).")

    bundle = _load_bundle(Path(args.bundle))
    target_url = _normalize_database_url(args.target)
    apply_mode = bool(args.apply)

    if apply_mode and not args.confirm_target:
        raise SystemExit("Refusing --apply without --confirm-target <substring>. Provide a substring of the intended target URL.")
    if apply_mode and args.confirm_target not in args.target:
        raise SystemExit("--confirm-target substring was not found in --target URL. Aborting.")

    engine = create_engine(target_url)
    metadata = MetaData()
    metadata.reflect(bind=engine)

    summary = {
        "mode": "APPLY" if apply_mode else "DRY_RUN",
        "append_missing": bool(args.append_missing),
        "target_dialect": engine.dialect.name,
    }
    print("MODE", summary["mode"])
    print("target_dialect", summary["target_dialect"])

    with engine.connect() as conn:
        _ensure_target_schema(conn, metadata)
        _ensure_alembic_head(conn, metadata, bundle, allow_mismatch=bool(args.allow_alembic_mismatch))
        _check_enums(conn)

        target_counts = _get_table_counts(conn, metadata)
        source_counts = {t: len(bundle.get("tables", {}).get(t, [])) for t in TABLE_ORDER}
        print("source_counts", source_counts)
        print("target_counts_before", target_counts)

        non_empty = [t for t, n in target_counts.items() if n > 0]
        if non_empty and not args.append_missing:
            raise SystemExit(
                "Target is non-empty; refusing to import. "
                f"Non-empty tables: {non_empty}. Use --append-missing to insert only missing PK rows (no updates/deletes)."
            )

        plan = []
        for table_name in TABLE_ORDER:
            table = metadata.tables[table_name]
            rows = bundle.get("tables", {}).get(table_name, [])
            existing = _existing_ids(conn, table)
            to_insert = []
            skipped_existing = 0
            for row in rows:
                pk_cols = list(table.primary_key.columns)
                if len(pk_cols) == 1:
                    pk = row.get(pk_cols[0].name)
                    if pk in existing:
                        skipped_existing += 1
                        continue
                else:
                    pk = tuple(row.get(c.name) for c in pk_cols)
                    if pk in existing:
                        skipped_existing += 1
                        continue
                to_insert.append(_prepare_row(table, row))
            plan.append((table_name, table, to_insert, skipped_existing, len(rows)))
            print(f"plan {table_name}: source={len(rows)} existing_skip={skipped_existing} will_insert={len(to_insert)}")

        if not apply_mode:
            print("DRY_RUN_OK no changes written.")
            return

    # Apply in a transaction.
    with engine.begin() as conn:
        metadata = MetaData()
        metadata.reflect(bind=conn)
        _ensure_target_schema(conn, metadata)
        # Re-check counts inside transaction for safety.
        target_counts = _get_table_counts(conn, metadata)
        non_empty = [t for t, n in target_counts.items() if n > 0]
        if non_empty and not args.append_missing:
            raise SystemExit(f"Target became non-empty before apply: {non_empty}")

        for table_name in TABLE_ORDER:
            table = metadata.tables[table_name]
            rows = bundle.get("tables", {}).get(table_name, [])
            existing = _existing_ids(conn, table)
            to_insert = []
            for row in rows:
                pk_cols = list(table.primary_key.columns)
                pk = row.get(pk_cols[0].name) if len(pk_cols) == 1 else tuple(row.get(c.name) for c in pk_cols)
                if pk in existing:
                    continue  # never update/delete existing
                to_insert.append(_prepare_row(table, row))
            if to_insert:
                conn.execute(table.insert(), to_insert)
                print(f"inserted {table_name}: {len(to_insert)}")

        seq_msgs = _reset_sequences(conn, metadata)
        for m in seq_msgs:
            print(m)

        final_counts = _get_table_counts(conn, metadata)
        print("target_counts_after", final_counts)

        rel_problems = _verify_relationships(conn, metadata)
        if rel_problems:
            raise SystemExit("Relationship verification failed: " + "; ".join(rel_problems))
        print("relationship_check=ok")

        # Enum value check (that imported data values are valid) is implicit via DB constraints.
        print("APPLY_OK")


if __name__ == "__main__":
    main()