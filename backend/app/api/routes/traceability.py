from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_admin
from app.services import traceability as trace_service

router = APIRouter(tags=["traceability"])


@router.get("/trace/{code}")
def verify_batch(code: str, db: Session = Depends(get_db)):
    """Public batch verification endpoint. Exposes only non-sensitive batch/product/certificate info."""
    batch = trace_service.get_batch_by_traceability_code_or_404(db, code)
    return {
        "traceability_code": batch.traceability_code,
        "batch_number": batch.batch_number,
        "product_name": batch.product.name,
        "grade": batch.product.grade,
        "category": batch.product.category,
        "diameter": batch.product.diameter,
        "length": batch.product.length,
        "unit": batch.unit,
        "received_quantity": str(batch.received_quantity),
        "status": batch.status.value,
        "received_at": batch.received_at.isoformat(),
        "manufacturer": "Thirupathy Bright Industries (TBI)",
        "documents": [
            {
                "id": d.id,
                "document_type": d.document_type,
                "filename": d.original_filename,
                "uploaded_at": d.uploaded_at.isoformat(),
            }
            for d in batch.documents
        ],
    }


@router.get("/trace/{code}/qr")
def batch_qr(code: str, db: Session = Depends(get_db)):
    """Public QR code (PNG) for a batch traceability URL."""
    batch = trace_service.get_batch_by_traceability_code_or_404(db, code)
    url = trace_service.build_public_verification_url(batch.traceability_code)
    png = trace_service.generate_qr_png_bytes(url)
    return Response(content=png, media_type="image/png")


@router.post("/inventory/batches/{batch_id}/documents")
def upload_batch_document(
    batch_id: int,
    file: UploadFile = File(...),
    notes: str | None = Form(default=None),
    db: Session = Depends(get_db),
    _admin=Depends(get_current_admin),
):
    """Admin upload of MTC/certificate for a batch. Stores file + metadata."""
    doc = trace_service.save_mtc_document(db, batch_id, file, notes=notes)
    return {
        "id": doc.id,
        "batch_id": doc.batch_id,
        "document_type": doc.document_type,
        "original_filename": doc.original_filename,
        "content_type": doc.content_type,
        "size_bytes": doc.size_bytes,
        "notes": doc.notes,
        "uploaded_at": doc.uploaded_at.isoformat(),
    }


@router.get("/inventory/batches/{batch_id}/documents/{document_id}")
def download_batch_document(batch_id: int, document_id: int, db: Session = Depends(get_db), _admin=Depends(get_current_admin)):
    doc, data = trace_service.get_document_or_404(db, batch_id, document_id)
    return Response(
        content=data,
        media_type=doc.content_type,
        headers={"Content-Disposition": f'attachment; filename="{doc.original_filename}"'},
    )