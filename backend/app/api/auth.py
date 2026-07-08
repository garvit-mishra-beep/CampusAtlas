"""Authentication endpoints — login and current user."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import (
    CurrentUser,
    create_access_token,
    ensure_bootstrap_admin,
    get_current_user,
    verify_password,
)
from app.core.rate_limiter import login_limiter
from app.db.models import User, UserRole
from app.db.session import get_async_db


router = APIRouter(prefix="/auth", tags=["auth"])


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: "UserInfo"


class UserInfo(BaseModel):
    id: str
    username: str
    role: str
    max_tier_level: int


class MeResponse(BaseModel):
    id: str
    username: str
    role: str
    max_tier_level: int


@router.post("/login", response_model=TokenResponse)
async def login(
    form: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_async_db),
    request: Request = None,
):
    """Username + password login. Returns a JWT access token.

    On first boot, if the users table is empty and ADMIN_PASSWORD_HASH is set
    in the environment, a bootstrap admin is created automatically.

    Rate-limited to 5 attempts per 60 seconds per client IP.
    """
    client_ip = request.client.host if request and request.client else "unknown"
    allowed, retry_after = login_limiter.check(client_ip)
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many login attempts. Retry after {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    await ensure_bootstrap_admin(db)

    result = await db.execute(select(User).where(User.username == form.username))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active or not verify_password(form.password, user.password_hash):
        # Same error for "no such user" and "wrong password" — do not leak which.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    # Update last_login_at
    user.last_login_at = datetime.now(timezone.utc)
    await db.commit()

    token, expires_in = create_access_token(
        user_id=user.id,
        username=user.username,
        role=user.role,
        max_tier_level=user.max_tier_level,
    )
    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserInfo(
            id=str(user.id),
            username=user.username,
            role=user.role.value if isinstance(user.role, UserRole) else user.role,
            max_tier_level=user.max_tier_level,
        ),
    )


@router.get("/me", response_model=MeResponse)
async def me(current_user: CurrentUser = Depends(get_current_user)):
    return MeResponse(
        id=str(current_user.id),
        username=current_user.username,
        role=current_user.role,
        max_tier_level=current_user.max_tier_level,
    )


TokenResponse.model_rebuild()
