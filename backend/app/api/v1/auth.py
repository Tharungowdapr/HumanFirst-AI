"""Authentication endpoints."""
from __future__ import annotations

from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import client_ip, get_current_user, login_limiter
from app.core.audit import record_audit
from app.core.exceptions import UnauthorizedError
from app.core.security import create_access_token, create_refresh_token, hash_password, verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest, TokenResponse, UserResponse

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/login", response_model=TokenResponse, summary="Authenticate and receive short-lived JWTs")
async def login(payload: LoginRequest, request: Request, db: AsyncSession = Depends(get_db)):
    ip = await client_ip(request)
    login_limiter.check(ip)
    user = (await db.execute(select(User).where(User.email == payload.email.lower()))).scalar_one_or_none()
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        await record_audit(
            db,
            org_id=user.org_id if user else uuid.uuid5(uuid.NAMESPACE_URL, "humanfirst-demo-org"),
            action="auth.login.failed",
            resource_type="user",
            summary="Failed authentication attempt",
            ip_address=ip,
            metadata={"email_domain": payload.email.split("@")[-1]},
        )
        await db.commit()
        raise UnauthorizedError("Incorrect email or password", code="invalid_credentials")
    user.last_login = datetime.now(timezone.utc)
    await record_audit(
        db,
        org_id=user.org_id,
        actor=user,
        action="auth.login.succeeded",
        resource_type="user",
        resource_id=str(user.id),
        summary="User authenticated",
        ip_address=ip,
    )
    await db.commit()
    config = __import__("app.core.config", fromlist=["get_settings"]).get_settings()
    return TokenResponse(
        access_token=create_access_token(str(user.id), user.role.value, str(user.org_id)),
        refresh_token=create_refresh_token(str(user.id), user.role.value, str(user.org_id)),
        expires_in=config.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Log out (client discards tokens)")
async def logout(user: User = Depends(get_current_user)):
    """JWTs are stateless: clients discard them. Server-side revocation is a future enhancement."""
    return None


@router.get("/me", response_model=UserResponse, summary="Return the authenticated user profile")
async def me(user: User = Depends(get_current_user)):
    return user
