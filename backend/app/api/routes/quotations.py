from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_admin, get_current_user, get_current_customer_profile
from app.models.quotation import QuotationStatus
from app.models.user import User, UserRole
from app.schemas.quotation import (
    OrderRead,
    QuotationAcceptResponse,
    QuotationCreate,
    QuotationQuoteRequest,
    QuotationRead,
)
from app.services import quotation as quotation_service

router = APIRouter(prefix="/quotations", tags=["quotations"])


@router.get("", response_model=list[QuotationRead])
def list_quotations(
    status_filter: QuotationStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Admin sees all; customer sees only their own.
    customer_profile_id = None
    if current_user.role == UserRole.CUSTOMER:
        profile = get_current_customer_profile(current_user, db)  # type: ignore[arg-type]
        customer_profile_id = profile.id
    return quotation_service.list_quotations(db, status_filter=status_filter, customer_profile_id=customer_profile_id)


@router.post("", response_model=QuotationRead, status_code=status.HTTP_201_CREATED)
def create_quotation(
    payload: QuotationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QuotationRead:
    # Customer submits RFQ (tied to their profile). Admin can also create on behalf if needed later.
    profile = None
    if current_user.role == UserRole.CUSTOMER:
        profile = get_current_customer_profile(current_user, db)  # type: ignore[arg-type]
    elif current_user.role != UserRole.ADMIN:
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Not authorized.")
    return quotation_service.create_quotation_request(db, payload, customer_profile=profile)


@router.get("/{quotation_id}", response_model=QuotationRead)
def get_quotation(quotation_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> QuotationRead:
    q = quotation_service.get_quotation_or_404(db, quotation_id)
    if current_user.role == UserRole.CUSTOMER:
        profile = get_current_customer_profile(current_user, db)  # type: ignore[arg-type]
        if q.customer_profile_id != profile.id:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Quotation not found.")
    return q


@router.post("/{quotation_id}/quote", response_model=QuotationRead)
def quote_quotation(
    quotation_id: int, payload: QuotationQuoteRequest, db: Session = Depends(get_db), _admin=Depends(get_current_admin)
) -> QuotationRead:
    return quotation_service.submit_quotation_pricing(db, quotation_id, payload)


@router.post("/{quotation_id}/accept", response_model=QuotationAcceptResponse)
def accept_quotation(quotation_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> QuotationAcceptResponse:
    profile = None
    if current_user.role == UserRole.CUSTOMER:
        profile = get_current_customer_profile(current_user, db)  # type: ignore[arg-type]
    elif current_user.role != UserRole.ADMIN:
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Not authorized.")
    quotation, order = quotation_service.accept_quotation(db, quotation_id, customer_profile_id=(profile.id if profile else None))
    # Generate certificate on successful confirmation (idempotent in service).
    from app.services import certificate as certificate_service
    certificate_service.generate_certificate_for_order(db, order.id)
    quotation = quotation_service.get_quotation_or_404(db, quotation.id)
    order = quotation_service.get_order_or_404(db, order.id)
    return QuotationAcceptResponse(quotation=quotation, order=order)


@router.post("/{quotation_id}/reject", response_model=QuotationRead)
def reject_quotation(quotation_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> QuotationRead:
    profile_id = None
    if current_user.role == UserRole.CUSTOMER:
        profile = get_current_customer_profile(current_user, db)  # type: ignore[arg-type]
        profile_id = profile.id
    return quotation_service.reject_quotation(db, quotation_id, customer_profile_id=profile_id)
