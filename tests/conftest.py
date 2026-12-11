"""Test setup with strict guards preventing accidental schema drops on non-test DBs.

The integration tests wipe and rebuild their database, so they only run when
TEST_DB_NAME is set to a throwaway local test database (name must start with
'test_' or end with '_test'):

    createdb creamos_test
    TEST_DB_NAME=creamos_test pytest tests
"""

import os
from pathlib import Path

import pytest

FORBIDDEN_DB_NAMES = {"postgres", "neondb", "creamos", "prod", "production", "main"}
LOCAL_HOSTS = {"", "localhost", "127.0.0.1", "::1", "db", "postgres"}

ORIGINAL_DB_NAME = os.getenv("DB_NAME", "").strip()
TEST_DB_NAME = os.getenv("TEST_DB_NAME", "").strip()


def validate_test_database_target(
    test_db_name: str,
    *,
    original_db_name: str = "",
    db_host: str = "localhost",
    allow_remote: bool = False,
) -> None:
    """Refuse to drop schemas unless the target passes strict test-only checks."""
    lower = test_db_name.strip().lower()
    if not lower:
        raise RuntimeError("TEST_DB_NAME is empty.")
    if lower in FORBIDDEN_DB_NAMES:
        raise RuntimeError(
            f"Refusing to wipe protected database name '{test_db_name}'."
        )
    if not (lower.endswith("_test") or lower.startswith("test_")):
        raise RuntimeError(
            f"TEST_DB_NAME '{test_db_name}' must start with 'test_' or end with '_test'."
        )
    if (
        original_db_name
        and lower == original_db_name.strip().lower()
        and not (
            original_db_name.lower().endswith("_test")
            or original_db_name.lower().startswith("test_")
        )
    ):
        raise RuntimeError(
            f"TEST_DB_NAME '{test_db_name}' must not match non-test DB_NAME."
        )

    host = (db_host or "").strip().lower()
    if "neon.tech" in host:
        raise RuntimeError(
            f"Refusing to run destructive test schema reset against Neon host '{host}'."
        )
    if not allow_remote and host not in LOCAL_HOSTS:
        raise RuntimeError(
            f"Refusing to run destructive test schema reset against non-local host '{host}'. "
            "Set ALLOW_REMOTE_TEST_DB=true only for dedicated throwaway CI hosts."
        )


if TEST_DB_NAME:
    validate_test_database_target(
        TEST_DB_NAME,
        original_db_name=ORIGINAL_DB_NAME,
        db_host=os.getenv("DB_HOST", "localhost"),
        allow_remote=os.getenv("ALLOW_REMOTE_TEST_DB", "false").lower() == "true",
    )
    os.environ["DB_NAME"] = TEST_DB_NAME
    os.environ.pop("DATABASE_URL", None)
    os.environ.pop("DATABASE_URL_UNPOOLED", None)

from fastapi.testclient import TestClient  # noqa: E402

from backend.auth import get_current_user  # noqa: E402
from backend.database import close_pool, get_connection  # noqa: E402
from backend.main import app  # noqa: E402
from backend.rate_limit import reset_rate_limits  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = (ROOT / "database" / "schema.sql").read_text(encoding="utf-8")
MIGRATION = (
    ROOT / "database" / "migrations" / "001_sync_schema_with_backend.sql"
).read_text(encoding="utf-8")
MIGRATION_002 = (
    ROOT / "database" / "migrations" / "002_workspaces_and_audit.sql"
).read_text(encoding="utf-8")


def pytest_collection_modifyitems(items):
    if TEST_DB_NAME:
        return
    skip_marker = pytest.mark.skip(
        reason="Set TEST_DB_NAME to a throwaway *_test database to run DB integration tests."
    )
    for item in items:
        if Path(str(item.fspath)).resolve().is_relative_to(ROOT / "tests"):
            item.add_marker(skip_marker)


def run_sql(sql):
    connection = get_connection()
    try:
        connection.autocommit = True
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_database();")
            actual_db = cursor.fetchone()[0]
            if actual_db != TEST_DB_NAME:
                raise RuntimeError(
                    f"Connected to '{actual_db}', expected test database '{TEST_DB_NAME}'."
                )
            cursor.execute(sql)
    finally:
        connection.close()


@pytest.fixture
def db():
    """A freshly created throwaway test database for each test."""
    if not TEST_DB_NAME:
        pytest.skip("Set TEST_DB_NAME to a throwaway *_test database to run DB tests.")
    validate_test_database_target(
        TEST_DB_NAME,
        original_db_name=ORIGINAL_DB_NAME,
        db_host=os.getenv("DB_HOST", "localhost"),
        allow_remote=os.getenv("ALLOW_REMOTE_TEST_DB", "false").lower() == "true",
    )
    reset_rate_limits()
    close_pool()
    run_sql("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    run_sql(SCHEMA)
    return run_sql


@pytest.fixture
def raw_client(db):
    """A client with real authentication (no overrides), for auth & tenant tests."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def client(db):
    """A client signed in as owner of workspace 1, so API tests can focus on data."""
    app.dependency_overrides[get_current_user] = lambda: {
        "user_id": 1,
        "workspace_id": 1,
        "workspace_name": "CreamXEmirates",
        "is_demo_sandbox": False,
        "email": "tests@creamos.io",
        "role": "owner",
        "name": "Test User",
    }
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_current_user, None)


@pytest.fixture
def seed(client):
    """One customer and one product (sells at 499, costs 120) in workspace 1."""
    client.post("/customers", json={
        "name": "Asha", "phone": "9000000001",
        "address": "Kochi", "pincode": "682001",
    })
    client.post("/products", json={
        "name": "Night Cream", "selling_price": 499, "cost_price": 120,
    })
    return client
