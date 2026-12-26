"""Upload existing local uploads/ files to the configured object storage backend.

Dry-run by default. No writes unless --apply is passed.
Preserves keys/filenames so existing DB references continue to resolve.

Usage (from backend/):
  # Dry-run (no uploads)
  .\.venv\Scripts\python.exe scripts/migrate_uploads_to_storage.py --source ./uploads

  # Apply (uploads to configured STORAGE_BACKEND, e.g. s3)
  set STORAGE_BACKEND=s3
  set S3_BUCKET=...
  ...
  .\.venv\Scripts\python.exe scripts/migrate_uploads_to_storage.py --source ./uploads --apply
"""
from __future__ import annotations

import argparse
from pathlib import Path
import mimetypes
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import settings
from app.services.storage import get_storage


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate local uploads to configured storage backend (dry-run by default).")
    parser.add_argument("--source", default="./uploads", help="Local uploads directory")
    parser.add_argument("--apply", action="store_true", help="Actually upload files")
    args = parser.parse_args()

    source = Path(args.source)
    if not source.exists():
        raise SystemExit(f"Source directory not found: {source}")

    files = [p for p in sorted(source.rglob("*")) if p.is_file()]
    print(f"backend={settings.storage_backend} files={len(files)} apply={args.apply}")

    storage = get_storage() if args.apply else None
    for p in files:
        key = str(p.relative_to(source)).replace("\\", "/")
        content_type = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        size = p.stat().st_size
        print(f"{'UPLOAD' if args.apply else 'DRYRUN'} {key} size={size} type={content_type}")
        if args.apply:
            data = p.read_bytes()
            storage.put_bytes(key, data, content_type)  # type: ignore[union-attr]
            if not storage.exists(key):  # type: ignore[union-attr]
                raise SystemExit(f"Upload verification failed for {key}")
            print(f"OK {key}")

    print("DONE")


if __name__ == "__main__":
    main()