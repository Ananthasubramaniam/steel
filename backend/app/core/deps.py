from datetime import datetime
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.security import decode_access_token
from app.models.user import CustomerProfile, User, UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.api_v1_prefix}/auth/login")
oauth2_scheme_optional = OAuth2PasswordBearer(tokenUrl=f"{settings.api_v1_prefix}/auth/login", auto_error=False)


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = decode_access_token(token)
        sub = payload.get("sub")
        if sub is None:
            raise credentials_exc
        user_id = int(sub)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise credentials_exc

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise credentials_exc
    return user


def get_current_user_optional(
    token: Annotated[str | None, Depends(oauth2_scheme_optional)],
    db: Annotated[Session, Depends(get_db)],
) -> User | None:
    if not token:
        return None
    try:
        return get_current_user(token, db)  # type: ignore[arg-type]
    except HTTPException:
        return None


def require_role(*roles: UserRole):
    def _dep(current_user: Annotated[User, Depends(get_current_user)]) -> User:
        if current_user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized for this action.")
        return current_user

    return _dep


def get_current_admin(current_user: Annotated[User, Depends(require_role(UserRole.ADMIN))]) -> User:
    return current_user


def get_current_customer(current_user: Annotated[User, Depends(require_role(UserRole.CUSTOMER))]) -> User:
    return current_user


def get_current_customer_profile(
    current_user: Annotated[User, Depends(get_current_customer)],
    db: Annotated[Session, Depends(get_db)],
) -> CustomerProfile:
    profile = db.scalar(select(CustomerProfile).where(CustomerProfile.user_id == current_user.id))
    if not profile:
        # Self-heal for legacy/seed edge cases.
        profile = CustomerProfile(
            user_id=current_user.id,
            name=current_user.full_name,
            company_name=current_user.company_name,
            email=current_user.email,
            phone=current_user.phone,
            is_active=True,
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)
    if not profile.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Customer account is inactive.")
    return profile
