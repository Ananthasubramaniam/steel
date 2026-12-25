import io
import os
import uuid
from datetime import datetime
from pathlib import Path

import qrcode
from fastapi import HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models.inventory import BatchDocument, InventoryBatch


ALLOWED_CONTENT_TYPES = {
    "application/pdf": ".pdf",
    "image/jpeg": ".jpg",
    "image/png": ".png",
}


def _uploads_dir() -> Path:
    p = Path(settings.upload_dir)
    if not p.is_absolute():
        # resolve relative to backend working dir
        p = Path.cwd() / p
    p.mkdir(parents=True, exist_ok=True)
    (p / "mtc").mkdir(parents=True, exist_ok=True)
    return p


def get_batch_by_traceability_code_or_404(db: Session, code: str) -> InventoryBatch:
    batch = db.scalar(
        select(InventoryBatch)
        .options(
            joinedload(InventoryBatch.product),
            joinedload(InventoryBatch.warehouse),
            joinedload(InventoryBatch.documents),
        )
        .where(InventoryBatch.traceability_code == code.strip().upper())
    )
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Batch not found for traceability code.")
    return batch


def get_batch_by_id_or_404(db: Session, batch_id: int) -> InventoryBatch:
    batch = db.scalar(
        select(InventoryBatch)
        .options(
            joinedload(InventoryBatch.product),
            joinedload(InventoryBatch.warehouse),
            joinedload(InventoryBatch.documents),
        )
        .where(InventoryBatch.id == batch_id)
    )
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory batch not found.")
    return batch


def build_public_verification_url(traceability_code: str) -> str:
    base = settings.public_base_url.rstrip("/")
    return f"{base}/trace/{traceability_code}"


def generate_qr_png_bytes(data: str) -> bytes:
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def save_mtc_document(db: Session, batch_id: int, file: UploadFile, notes: str | None = None) -> BatchDocument:
    batch = db.get(InventoryBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Inventory batch not found.")

    content_type = (file.content_type or "").lower().strip()
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Unsupported file type. Allowed: PDF, JPG, PNG.",
        )

    data = file.file.read()
    max_bytes = 10 * 1024 * 1024
    if not data:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Uploaded file is empty.")
    if len(data) > max_bytes:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="File too large (max 10 MB).")

    ext = ALLOWED_CONTENT_TYPES[content_type]
    safe_name = f"batch_{batch.id}_{uuid.uuid4().hex}{ext}"
    dest = _uploads_dir() / "mtc" / safe_name
    dest.write_bytes(data)

    doc = BatchDocument(
        batch_id=batch.id,
        document_type="MTC",
        original_filename=file.filename or safe_name,
        stored_filename=safe_name,
        content_type=content_type,
        size_bytes=len(data),
        notes=notes.strip() if notes else None,
        uploaded_at=datetime.utcnow(),
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def get_document_or_404(db: Session, batch_id: int, document_id: int) -> tuple[BatchDocument, Path]:
    doc = db.scalar(select(BatchDocument).where(BatchDocument.id == document_id, BatchDocument.batch_id == batch_id))
    if not doc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found for this batch.")
    path = _uploads_dir() / "mtc" / doc.stored_filename
    if not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored document file is missing.")
    return doc, path
