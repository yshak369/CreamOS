import logging
import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import (  # noqa: F401 - ensures .env is loaded before env reads
    DEFAULT_DEV_SECRET,
    get_jwt_algorithm,
    get_jwt_expire_minutes,
    get_jwt_secret,
    validate_security_config,
)

logger = logging.getLogger("creamos.auth")

DEMO_USER_NAME = os.getenv("DEMO_USER_NAME", "CreamOS Showcase Viewer")
DEMO_USER_EMAIL = os.getenv("DEMO_USER_EMAIL", "demo@creamos.io")
DEMO_USER_PASSWORD = os.getenv("DEMO_USER_PASSWORD", "Demo@1234")

bearer_scheme = HTTPBearer(auto_error=False)


def warn_if_default_secret() -> None:
    """Backwards-compatible alias for startup security validation."""
    validate_security_config()


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(
    user_id: int,
    email: str,
    role: str,
    name: str,
    workspace_id: int = 1,
    workspace_name: str = "CreamXEmirates",
    is_demo_sandbox: bool = False,
) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "email": email,
        "role": role,
        "name": name,
        "wid": int(workspace_id),
        "wname": workspace_name,
        "demo": bool(is_demo_sandbox),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=get_jwt_expire_minutes())).timestamp()),
    }
    return jwt.encode(payload, get_jwt_secret(), algorithm=get_jwt_algorithm())


def decode_access_token(token: str) -> dict:
    try:
        return jwt.decode(
            token,
            get_jwt_secret(),
            algorithms=[get_jwt_algorithm()],
        )
    except jwt.ExpiredSignatureError as exc:
        logger.info("Rejected expired JWT token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        logger.warning("Rejected invalid JWT token")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)
    return {
        "user_id": int(payload["sub"]),
        "workspace_id": int(payload.get("wid", 1)),
        "workspace_name": payload.get("wname", "CreamXEmirates"),
        "is_demo_sandbox": bool(payload.get("demo", False)),
        "email": payload["email"],
        "role": payload.get("role", "analyst"),
        "name": payload.get("name", "User"),
    }


def require_owner(current_user: dict = Depends(get_current_user)) -> dict:
    """Restrict write/mutation operations to workspace owners."""
    if current_user.get("role") != "owner":
        logger.warning(
            "Forbidden write attempt by user_id=%s workspace_id=%s role=%s",
            current_user.get("user_id"),
            current_user.get("workspace_id"),
            current_user.get("role"),
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Owner role required for this action.",
        )
    return current_user
