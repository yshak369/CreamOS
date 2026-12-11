import logging
import os
import re
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg2 import errors

from . import config  # noqa: F401 - loads .env before reading any settings
from .auth import get_current_user
from .config import validate_security_config
from .database import close_pool, ensure_auth_schema, get_cursor
from .logging_config import request_id_ctx, setup_logging
from .routers import analytics, auth, customers, expenses, orders, payments, products

logger = logging.getLogger("creamos.api")

_REQUEST_ID_SAFE_RE = re.compile(r"[^A-Za-z0-9._-]")


def _sanitize_request_id(raw: str | None) -> str:
    if not raw:
        return uuid.uuid4().hex[:12]
    cleaned = _REQUEST_ID_SAFE_RE.sub("", raw)[:64]
    return cleaned or uuid.uuid4().hex[:12]


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    validate_security_config()
    ensure_auth_schema()
    logger.info("CreamOS API startup complete")
    yield
    logger.info("CreamOS API shutting down")
    close_pool()


app = FastAPI(title="CreamOS API", version="1.2.0", lifespan=lifespan)

cors_origins = os.getenv(
    "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
)
cors_origin_regex = os.getenv("CORS_ORIGIN_REGEX") or None

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        origin.strip().rstrip("/")
        for origin in cors_origins.split(",")
        if origin.strip()
    ],
    allow_origin_regex=cors_origin_regex,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def request_logging_middleware(request: Request, call_next):
    """Tag every request with a sanitized request ID and log while context is active."""
    request_id = _sanitize_request_id(request.headers.get("X-Request-ID"))
    request.state.request_id = request_id
    token = request_id_ctx.set(request_id)
    started_at = time.perf_counter()

    try:
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - started_at) * 1000
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "%s %s -> %d (%.2fms)",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
        )
        return response
    except Exception:
        elapsed_ms = (time.perf_counter() - started_at) * 1000
        logger.exception(
            "Unhandled error on %s %s (%.2fms)",
            request.method,
            request.url.path,
            elapsed_ms,
        )
        return JSONResponse(
            status_code=500,
            content={"detail": "Internal server error", "request_id": request_id},
            headers={"X-Request-ID": request_id},
        )
    finally:
        request_id_ctx.reset(token)


# Database rule violations are the caller's mistake, not a server crash.
@app.exception_handler(errors.ForeignKeyViolation)
async def foreign_key_violation(request: Request, exc):
    req_id = getattr(request.state, "request_id", None)
    headers = {"X-Request-ID": req_id} if req_id else {}
    return JSONResponse(
        status_code=400,
        content={"detail": "A referenced record does not exist."},
        headers=headers,
    )


@app.exception_handler(errors.CheckViolation)
async def check_violation(request: Request, exc):
    req_id = getattr(request.state, "request_id", None)
    headers = {"X-Request-ID": req_id} if req_id else {}
    return JSONResponse(
        status_code=400,
        content={"detail": "A value is outside its allowed range."},
        headers=headers,
    )


# Public auth routes (with per-endpoint rate limiting).
app.include_router(auth.router)

# Every business-data router requires a valid workspace-scoped JWT.
for module in (customers, products, orders, payments, expenses, analytics):
    app.include_router(module.router, dependencies=[Depends(get_current_user)])


@app.get("/")
def home():
    return {"message": "CreamOS API is running"}


@app.get("/health")
def health_check():
    """Fast process liveness probe (does not query the database)."""
    return {"status": "ok", "service": "creamos-api"}


@app.get("/ready")
def readiness_check():
    """Database readiness probe returning 503 when PostgreSQL is unavailable."""
    try:
        with get_cursor() as cursor:
            cursor.execute("SELECT 1;")
    except Exception as exc:
        logger.error("Readiness check failed: %s", exc)
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "database": "unavailable"},
        )
    return {"status": "ready", "database": "ok"}


@app.get("/test-db")
def test_db():
    with get_cursor() as cursor:
        cursor.execute("SELECT 1;")

    return {"message": "PostgreSQL connection successful"}
