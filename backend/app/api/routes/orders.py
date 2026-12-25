from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_admin, get_current_user, get_current_customer_profile
from app.models.user import User, UserRole
from app.schemas.quotation import OrderRead
from app.services import quotation as quotation_service

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("", response_model=list[OrderRead])
def list_orders(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> list[OrderRead]:
    profile_id = None
    if current_user.role == UserRole.CUSTOMER:
        profile = get_current_customer_profile(current_user, db)  # type: ignore[arg-type]
        profile_id = profile.id
    elif current_user.role != UserRole.ADMIN:
        from fastapi import HTTPException
        raise HTTPException(status_code=403, detail="Not authorized.")
    return quotation_service.list_orders(db, customer_profile_id=profile_id)


@router.get("/{order_id}", response_model=OrderRead)
def get_order(order_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)) -> OrderRead:
    order = quotation_service.get_order_or_404(db, order_id)
    if current_user.role == UserRole.CUSTOMER:
        profile = get_current_customer_profile(current_user, db)  # type: ignore[arg-type]
        # enforce ownership via quotation
        from app.models.quotation import Quotation
        q = db.get(Quotation, order.quotation_id)
        if not q or q.customer_profile_id != profile.id:
            from fastapi import HTTPException
            raise HTTPException(status_code=404, detail="Order not found.")
    return order


@router.post("/{order_id}/cancel", response_model=OrderRead)
def cancel_order(order_id: int, db: Session = Depends(get_db), _admin=Depends(get_current_admin)) -> OrderRead:
    return quotation_service.cancel_order(db, order_id)


@router.post("/{order_id}/dispatch", response_model=OrderRead)
def dispatch_order(order_id: int, db: Session = Depends(get_db), _admin=Depends(get_current_admin)) -> OrderRead:
    return quotation_service.dispatch_order(db, order_id)
