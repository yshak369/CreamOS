"""Central configuration loader.

Imports and executes python-dotenv once at startup before any module reads
secrets or environment flags, avoiding import-order bugs across auth/database.
"""

import logging
import os

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("creamos.config")

DEFAULT_DEV_SECRET = "creamos-dev-secret-change-in-production"
MIN_PROD_SECRET_LENGTH = 32


def is_deployed_environment() -> bool:
    """Return True when running in production/staging or a cloud host."""
    app_env = os.getenv("APP_ENV", "development").strip().lower()
    if app_env in ("production", "prod", "staging"):
        return True
    if os.getenv("RENDER", "").strip().lower() == "true":
        return True
    if os.getenv("K_SERVICE"):  # Google Cloud Run
        return True
    if os.getenv("VERCEL") == "1":
        return True
    return False


def get_jwt_secret() -> str:
    return os.getenv("JWT_SECRET_KEY", "").strip() or DEFAULT_DEV_SECRET


def get_jwt_algorithm() -> str:
    return os.getenv("JWT_ALGORITHM", "HS256").strip() or "HS256"


def get_jwt_expire_minutes() -> int:
    return int(os.getenv("JWT_EXPIRE_MINUTES", "1440"))


def validate_security_config() -> None:
    """Fail fast in deployed environments if JWT_SECRET_KEY is missing or weak."""
    secret = get_jwt_secret()
    using_default = secret == DEFAULT_DEV_SECRET

    if is_deployed_environment():
        if using_default or len(secret) < MIN_PROD_SECRET_LENGTH:
            raise RuntimeError(
                "Refusing to start in a deployed environment without a strong "
                f"JWT_SECRET_KEY (must be non-default and at least {MIN_PROD_SECRET_LENGTH} chars)."
            )
    elif using_default:
        logger.warning(
            "Using default development JWT_SECRET_KEY. Set JWT_SECRET_KEY in production."
        )
