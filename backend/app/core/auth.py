"""Authentication and authorization.

V1 uses minimal username+password with a bootstrap admin user defined via
environment variables. The JWT carries the user's role and max_tier_level
so the query endpoint can enforce tier filtering without touching the
database on every request.
"""

from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.db.models import User, UserRole
from app.db.session import get_async_db


pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=True)


# === Password hashing ===

def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return pwd_context.verify(plain, hashed)
    except Exception:
        return False


# === JWT ===

def create_access_token(
    user_id: UUID,
    username: str,
    role: UserRole,
    max_tier_level: int,
) -> tuple[str, int]:
    """Returns (token, expires_in_seconds)."""
    expires_delta = timedelta(minutes=settings.JWT_EXPIRY_MINUTES)
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "username": username,
        "role": role.value if isinstance(role, UserRole) else role,
        "max_tier_level": max_tier_level,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    token = jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)
    return token, int(expires_delta.total_seconds())


class CurrentUser:
    """Lightweight user object passed to handlers. Avoids DB lookup per request."""

    def __init__(self, user_id: UUID, username: str, role: str, max_tier_level: int):
        self.id = user_id
        self.username = username
        self.role = role
        self.max_tier_level = max_tier_level

    def __repr__(self) -> str:
        return f"<CurrentUser {self.username} role={self.role} max_tier={self.max_tier_level}>"


async def get_current_user(token: str = Depends(oauth2_scheme)) -> CurrentUser:
    credentials_exc = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM]
        )
        user_id_raw = payload.get("sub")
        username = payload.get("username")
        role = payload.get("role")
        max_tier = payload.get("max_tier_level", 3)
        if not user_id_raw or not username or not role:
            raise credentials_exc
        return CurrentUser(
            user_id=UUID(user_id_raw),
            username=username,
            role=role,
            max_tier_level=int(max_tier),
        )
    except (JWTError, ValueError):
        raise credentials_exc from None


def require_role(required: str):
    """Dependency factory. Returns 403 (not 401) when a valid JWT has the wrong role."""

    async def dependency(
        current_user: CurrentUser = Depends(get_current_user),
    ) -> CurrentUser:
        if current_user.role != required:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Required role: {required}",
            )
        return current_user

    return dependency


# === Bootstrap admin (used when the users table is empty) ===

async def ensure_bootstrap_admin(db: AsyncSession) -> None:
    """On startup, if no admin exists and ADMIN_PASSWORD_HASH is set, create one.

    Idempotent — safe to call on every boot.
    """
    if not settings.ADMIN_PASSWORD_HASH:
        return
    result = await db.execute(
        select(User).where(User.username == settings.ADMIN_USERNAME)
    )
    existing = result.scalar_one_or_none()
    if existing is not None:
        return
    admin = User(
        username=settings.ADMIN_USERNAME,
        password_hash=settings.ADMIN_PASSWORD_HASH,
        role=UserRole.ADMIN,
        max_tier_level=3,
        is_active=True,
    )
    db.add(admin)
    await db.commit()
