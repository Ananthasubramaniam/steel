from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import get_current_user
from app.models.user import CustomerProfile, User
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserRead
from app.services import auth as auth_service
from sqlalchemy import select

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> AuthResponse:
    return auth_service.login(db, payload)


@router.post("/register", response_model=AuthResponse)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> AuthResponse:
    # Public self-registration creates a CUSTOMER account only.
    return auth_service.register_customer(db, payload)


@router.get("/me", response_model=UserRead)
def me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserRead:
    profile_id = None
    if current_user.role.value == "CUSTOMER":
        profile = db.scalar(select(CustomerProfile).where(CustomerProfile.user_id == current_user.id))
        profile_id = profile.id if profile else None
    return auth_service._user_to_read(current_user, profile_id)
