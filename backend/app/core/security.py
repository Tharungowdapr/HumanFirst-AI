"""JWT creation/verification and password hashing utilities.

Security notice: tokens and passwords are NEVER logged in this module.
"""
from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import get_settings

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def _settings():
    return get_settings()


# ---------------------------------------------------------------------------
# Password utilities
# ---------------------------------------------------------------------------

def hash_password(plain: str) -> str:
    """Return bcrypt hash of plain-text password. Never log the input."""
    return _pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    """Compare plain-text password against stored hash."""
    return _pwd_context.verify(plain, hashed)


# ---------------------------------------------------------------------------
# Token utilities
# ---------------------------------------------------------------------------

def _build_payload(
    sub: str,
    role: str,
    org_id: str,
    expires_delta: timedelta,
    token_type: str = "access",
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": sub,
        "role": role,
        "org_id": org_id,
        "iat": now,
        "exp": now + expires_delta,
        "jti": str(uuid.uuid4()),
        "type": token_type,
    }
    if extra:
        payload.update(extra)
    return payload


def create_access_token(user_id: str, role: str, org_id: str) -> str:
    """Create a short-lived access JWT."""
    cfg = _settings()
    payload = _build_payload(
        sub=user_id,
        role=role,
        org_id=org_id,
        expires_delta=timedelta(minutes=cfg.ACCESS_TOKEN_EXPIRE_MINUTES),
        token_type="access",
    )
    return jwt.encode(payload, cfg.AUTH_SECRET_KEY, algorithm=cfg.ALGORITHM)


def create_refresh_token(user_id: str, role: str, org_id: str) -> str:
    """Create a long-lived refresh JWT."""
    cfg = _settings()
    payload = _build_payload(
        sub=user_id,
        role=role,
        org_id=org_id,
        expires_delta=timedelta(days=cfg.REFRESH_TOKEN_EXPIRE_DAYS),
        token_type="refresh",
    )
    return jwt.encode(payload, cfg.AUTH_SECRET_KEY, algorithm=cfg.ALGORITHM)


def verify_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    """
    Decode and validate JWT.

    Raises ValueError on any failure (expired, invalid signature, wrong type).
    Never logs the token value.
    """
    cfg = _settings()
    try:
        payload = jwt.decode(token, cfg.AUTH_SECRET_KEY, algorithms=[cfg.ALGORITHM])
    except JWTError as exc:
        raise ValueError("Invalid token") from exc

    if payload.get("type") != expected_type:
        raise ValueError(f"Expected token type '{expected_type}'")

    return payload


# ---------------------------------------------------------------------------
# Misc secure token generation
# ---------------------------------------------------------------------------

def generate_secure_token(nbytes: int = 32) -> str:
    """Generate a URL-safe secure random token (for CSRF, API keys, etc.)."""
    return secrets.token_urlsafe(nbytes)
