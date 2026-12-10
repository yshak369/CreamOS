import logging
import os
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg2 import errors

from .auth import get_current_user, warn_if_default_secret
from .database import close_pool, ensure_auth_schema, get_cursor
from .logging_config import request_id_ctx, setup_logging
from .routers import analytics, auth, customers, expenses, orders, payments, products

logger = logging.getLogger("creamos.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    warn_if_default_secret()
    ensure_auth_schema()
    logger.info("CreamOS API startup complete")
    yield
    logger.info("CreamOS API shutting down")
    close_pool()


app = FastAPI(title="CreamOS API", version="1.1.0", lifespan=lifespan)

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
    """Tag every request with an id and log its method, path, status and time."""
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    token = request_id_ctx.set(request_id)
    started_at = time.perf_counter()

    try:
        response = await call_next(request)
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


# Database rule violations are the caller's mistake, not a server crash.
@app.exception_handler(errors.ForeignKeyViolation)
async def foreign_key_violation(request, exc):
    return JSONResponse(
        status_code=400,
        content={"detail": "A referenced record does not exist."},
    )


@app.exception_handler(errors.CheckViolation)
async def check_violation(request, exc):
    return JSONResponse(
        status_code=400,
        content={"detail": "A value is outside its allowed range."},
    )


# Login and registration are public.
app.include_router(auth.router)

# Every business-data router requires a valid JWT.
for module in (customers, products, orders, payments, expenses, analytics):
    app.include_router(module.router, dependencies=[Depends(get_current_user)])


@app.get("/")
def home():
    return {"message": "CreamOS API is running"}


@app.get("/health")
def health_check():
    return {"status": "ok", "service": "creamos-api"}


@app.get("/test-db")
def test_db():
    with get_cursor() as cursor:
        cursor.execute("SELECT 1;")

    return {"message": "PostgreSQL connection successful"}
