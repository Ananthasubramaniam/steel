from fastapi import APIRouter, Depends
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_admin, get_current_user, get_current_customer_profile
from app.models.user import User, UserRole
from app.schemas.certificate import CertificateRead
from app.services import certificate as certificate_service

router = APIRouter(prefix="/certificates", tags=["certificates"])


@router.get("", response_model=list[CertificateRead])
def list_certificates(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    profile_id = None
    if current_user.role == UserRole.CUSTOMER:
        profile = get_current_customer_profile(current_user, db)  # type: ignore[arg-type]
        profile_id = profile.id
    elif current_user.role != UserRole.ADMIN:
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Not authorized.")
    return certificate_service.list_certificates(db, customer_profile_id=profile_id)


@router.get("/{certificate_id}", response_model=CertificateRead)
def get_certificate(certificate_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    cert = certificate_service.get_certificate_or_404(db, certificate_id)
    if current_user.role == UserRole.CUSTOMER:
        profile = get_current_customer_profile(current_user, db)  # type: ignore[arg-type]
        if cert.customer_profile_id != profile.id:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Certificate not found.")
    return cert


@router.get("/{certificate_id}/download")
def download_certificate(certificate_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    cert = certificate_service.get_certificate_or_404(db, certificate_id)
    if current_user.role == UserRole.CUSTOMER:
        profile = get_current_customer_profile(current_user, db)  # type: ignore[arg-type]
        if cert.customer_profile_id != profile.id:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Certificate not found.")
    data = certificate_service.certificate_pdf_bytes(cert, db)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{cert.certificate_number}.pdf"',
            "Cache-Control": "no-store",
        },
    )


@router.get("/public/{certificate_number}")
def verify_certificate(certificate_number: str, db: Session = Depends(get_db)):
    # Public endpoint (no auth) - returns only non-sensitive info.
    return certificate_service.public_verify(db, certificate_number)