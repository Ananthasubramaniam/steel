"""Read-only export of the local SQLite demo database to a JSON bundle.

This script NEVER writes to the source SQLite database.

Usage (from backend/):
  .\.venv\Scripts\python.exe scripts/export_sqlite_data.py --source sqlite:///./steel.db --out ./exports/steel-export.json
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import MetaData, create_engine, select, text


# FK-safe order (parents before children). Must include all business tables.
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

# Tables we intentionally do NOT copy as data (alembic manages this).
EXCLUDED_TABLES = {"alembic_version"}


def _json_default(value: Any):
    if isinstance(value, Decimal):
        # Preserve numeric precision as string.
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, bytes):
        return {"__bytes_hex__": value.hex()}
    return str(value)


def _normalize_sqlite_ro_url(url: str) -> str:
    # Force read-only mode for local SQLite file URLs where possible.
    if not url.startswith("sqlite"):
        return url
    if "mode=ro" in url:
        return url
    if url.startswith("sqlite:///file:"):
        sep = "&" if "?" in url else "?"
        return url + f"{sep}mode=ro&uri=true"
    if url.startswith("sqlite:///"):
        path = url[len("sqlite:///"):]
        # Use SQLite URI form for read-only.
        return f"sqlite:///file:{path}?mode=ro&uri=true"
    return url


def export_db(source_url: str, out_path: Path, uploads_dir: Path) -> dict:
    ro_url = _normalize_sqlite_ro_url(source_url)
    engine = create_engine(ro_url, connect_args={"check_same_thread": False, "uri": True} if ro_url.startswith("sqlite") else {})
    metadata = MetaData()
    metadata.reflect(bind=engine)

    missing = [t for t in TABLE_ORDER if t not in metadata.tables]
    if missing:
        raise SystemExit(f"Source is missing expected tables: {missing}")

    bundle: dict[str, Any] = {
        "meta": {
            "exported_at_utc": datetime.now(timezone.utc).isoformat(),
            "source_url_redacted": "sqlite:///<local>",
            "table_order": TABLE_ORDER,
        },
        "tables": {},
        "counts": {},
    }

    with engine.connect() as conn:
        # Alembic version (for reference only).
        if "alembic_version" in metadata.tables:
            rows = conn.execute(select(metadata.tables["alembic_version"])).mappings().all()
            bundle["meta"]["alembic_version"] = [dict(r) for r in rows]
        else:
            bundle["meta"]["alembic_version"] = []

        for table_name in TABLE_ORDER:
            table = metadata.tables[table_name]
            rows = conn.execute(select(table).order_by(*table.primary_key.columns)).mappings().all()
            records = []
            for row in rows:
                rec = {}
                for k, v in dict(row).items():
                    if isinstance(v, Decimal):
                        rec[k] = str(v)
                    elif isinstance(v, datetime):
                        rec[k] = v.isoformat()
                    else:
                        rec[k] = v
                records.append(rec)
            bundle["tables"][table_name] = records
            bundle["counts"][table_name] = len(records)

    # Upload manifest (files preserved on disk; not moved by this script).
    uploads = []
    if uploads_dir.exists():
        for p in sorted(uploads_dir.rglob("*")):
            if p.is_file():
                uploads.append({
                    "path": str(p.relative_to(uploads_dir)).replace("\\", "/"),
                    "size_bytes": p.stat().st_size,
                })
    bundle["meta"]["uploads_manifest"] = uploads
    bundle["meta"]["uploads_manifest_count"] = len(uploads)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(bundle, indent=2, default=_json_default), encoding="utf-8")
    return bundle


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only export of local SQLite DB to JSON bundle.")
    parser.add_argument("--source", default=os.getenv("SOURCE_DATABASE_URL", "sqlite:///./steel.db"), help="Source DB URL (default: local sqlite)")
    parser.add_argument("--out", default="./exports/steel-export.json", help="Output JSON path")
    parser.add_argument("--uploads-dir", default="./uploads", help="Uploads directory to manifest")
    args = parser.parse_args()

    bundle = export_db(args.source, Path(args.out), Path(args.uploads_dir))
    print("EXPORT_OK")
    print(f"out={args.out}")
    for t in TABLE_ORDER:
        print(f"{t}: {bundle['counts'][t]}")
    print(f"uploads_manifest_count: {bundle['meta']['uploads_manifest_count']}")


if __name__ == "__main__":
    main()