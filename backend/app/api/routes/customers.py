from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_admin
from app.core.security import hash_password
from app.models.user import CustomerProfile, User, UserRole
from app.schemas.customer import CustomerCreateRequest, CustomerRead, CustomerStatusUpdate

router = APIRouter(prefix="/customers", tags=["customers"])


def _read(p: CustomerProfile) -> CustomerRead:
    return CustomerRead(
        id=p.id, user_id=p.user_id, name=p.name, company_name=p.company_name,
        email=p.email, phone=p.phone, address=p.address, is_active=p.is_active,
    )


@router.get("", response_model=list[CustomerRead])
def list_customers(db: Session = Depends(get_db), _admin=Depends(get_current_admin)) -> list[CustomerRead]:
    rows = list(db.scalars(select(CustomerProfile).order_by(CustomerProfile.created_at.desc(), CustomerProfile.id.desc())).all())
    return [_read(r) for r in rows]


@router.post("", response_model=CustomerRead, status_code=status.HTTP_201_CREATED)
def create_customer(payload: CustomerCreateRequest, db: Session = Depends(get_db), _admin=Depends(get_current_admin)) -> CustomerRead:
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")
    user = User(
        email=payload.email,
        full_name=payload.name.strip(),
        password_hash=hash_password(payload.password),
        role=UserRole.CUSTOMER,
        is_active=True,
        company_name=payload.company_name.strip() if payload.company_name else None,
        phone=payload.phone.strip() if payload.phone else None,
    )
    db.add(user)
    db.flush()
    profile = CustomerProfile(
        user_id=user.id,
        name=payload.name.strip(),
        company_name=payload.company_name.strip() if payload.company_name else None,
        email=payload.email,
        phone=payload.phone.strip() if payload.phone else None,
        address=payload.address.strip() if payload.address else None,
        is_active=True,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return _read(profile)


@router.patch("/{customer_id}", response_model=CustomerRead)
def update_customer_status(customer_id: int, payload: CustomerStatusUpdate, db: Session = Depends(get_db), _admin=Depends(get_current_admin)) -> CustomerRead:
    profile = db.get(CustomerProfile, customer_id)
    if not profile:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Customer not found.")
    profile.is_active = payload.is_active
    if profile.user_id:
        user = db.get(User, profile.user_id)
        if user:
            user.is_active = payload.is_active
    db.commit()
    db.refresh(profile)
    return _read(profile)
