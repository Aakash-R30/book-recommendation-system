"""Password hashing and JWT authentication helpers for BookVerse."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import wraps
from typing import Any, Callable

import bcrypt
import jwt
from flask import g, jsonify, request

from app.config import settings


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: int, email: str) -> str:
    """Issue a signed HS256 JWT token for an authenticated user."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "iat": now,
        "exp": now + timedelta(hours=settings.JWT_EXPIRES_HOURS),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm="HS256")


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Decode and validate a JWT access token; return None if invalid or expired."""
    try:
        return jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        return None


def _extract_bearer_user_id() -> int | None:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None
    token = auth_header[7:].strip()
    if not token:
        return None
    payload = decode_access_token(token)
    if not payload or "sub" not in payload:
        return None
    try:
        return int(payload["sub"])
    except (TypeError, ValueError):
        return None


def login_required(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Flask route decorator requiring a valid Bearer JWT."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        user_id = _extract_bearer_user_id()
        if user_id is None:
            return jsonify({"error": "Authentication required", "code": "UNAUTHORIZED"}), 401
        g.current_user_id = user_id
        return fn(*args, **kwargs)

    return wrapper


def optional_auth(fn: Callable[..., Any]) -> Callable[..., Any]:
    """Flask route decorator attaching g.current_user_id if a valid Bearer JWT is supplied."""

    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> Any:
        g.current_user_id = _extract_bearer_user_id()
        return fn(*args, **kwargs)

    return wrapper
