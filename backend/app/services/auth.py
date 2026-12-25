from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.models.user import CustomerProfile, User, UserRole
from app.schemas.auth import AuthResponse, LoginRequest, RegisterRequest, UserRead


def _user_to_read(user: User, customer_profile_id: int | None = None) -> UserRead:
    return UserRead(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        company_name=user.company_name,
        phone=user.phone,
        customer_profile_id=customer_profile_id,
    )


def authenticate_user(db: Session, email: str, password: str) -> User:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is inactive.")
    return user


def login(db: Session, payload: LoginRequest) -> AuthResponse:
    user = authenticate_user(db, payload.email, payload.password)
    profile_id = None
    if user.role == UserRole.CUSTOMER:
        profile = db.scalar(select(CustomerProfile).where(CustomerProfile.user_id == user.id))
        profile_id = profile.id if profile else None
    token = create_access_token(user.id, role=user.role.value)
    return AuthResponse(access_token=token, user=_user_to_read(user, profile_id))


def register_customer(db: Session, payload: RegisterRequest) -> AuthResponse:
    email = payload.email.strip().lower()
    existing = db.scalar(select(User).where(User.email == email))
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="An account with this email already exists.")

    user = User(
        email=email,
        full_name=payload.full_name.strip(),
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
        name=user.full_name,
        company_name=user.company_name,
        email=user.email,
        phone=user.phone,
        is_active=True,
    )
    db.add(profile)
    db.commit()
    db.refresh(user)
    db.refresh(profile)

    token = create_access_token(user.id, role=user.role.value)
    return AuthResponse(access_token=token, user=_user_to_read(user, profile.id))


def seed_demo_users(db: Session) -> None:
    """Idempotent demo accounts for prototype."""
    from app.core.config import settings

    def ensure(email: str, password: str, full_name: str, role: UserRole, company: str | None = None):
        email_n = email.strip().lower()
        user = db.scalar(select(User).where(User.email == email_n))
        if not user:
            user = User(
                email=email_n,
                full_name=full_name,
                password_hash=hash_password(password),
                role=role,
                is_active=True,
                company_name=company,
            )
            db.add(user)
            db.flush()
        if role == UserRole.CUSTOMER:
            prof = db.scalar(select(CustomerProfile).where(CustomerProfile.user_id == user.id))
            if not prof:
                db.add(CustomerProfile(
                    user_id=user.id,
                    name=user.full_name,
                    company_name=user.company_name,
                    email=user.email,
                    phone=user.phone,
                    is_active=True,
                ))

    ensure(settings.seed_admin_email, settings.seed_admin_password, "TBI Admin", UserRole.ADMIN, "Thirupathy Bright Industries")
    ensure(settings.seed_customer_email, settings.seed_customer_password, "Acme Buyer", UserRole.CUSTOMER, "Acme Constructions")
    db.commit()
