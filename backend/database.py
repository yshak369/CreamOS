import logging
import os
import threading
from contextlib import contextmanager

import psycopg2
from psycopg2.extras import RealDictCursor
from psycopg2.pool import ThreadedConnectionPool

from . import config  # noqa: F401 - ensures .env is loaded first
from .auth import DEMO_USER_EMAIL, DEMO_USER_NAME, DEMO_USER_PASSWORD, hash_password

logger = logging.getLogger("creamos.database")

_pool = None
_pool_lock = threading.Lock()


def _connection_settings():
    # A single DATABASE_URL (used on Render / Cloud Run / hosted Postgres) wins
    # over the individual DB_* variables (used locally and in Docker Compose).
    database_url = os.getenv("DATABASE_URL", "").strip().strip('"').strip("'").strip()
    if database_url:
        return {"dsn": database_url}

    return {
        "host": os.getenv("DB_HOST"),
        "port": os.getenv("DB_PORT"),
        "database": os.getenv("DB_NAME"),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
    }


def get_pool():
    """Create the connection pool on first use (so importing the app never
    needs a running database)."""
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = ThreadedConnectionPool(
                    minconn=1,
                    maxconn=int(os.getenv("DB_POOL_MAX", "10")),
                    **_connection_settings(),
                )
    return _pool


def close_pool():
    global _pool
    if _pool is not None:
        _pool.closeall()
        _pool = None


def get_connection():
    """A standalone connection (not pooled). Prefer get_cursor()."""
    return psycopg2.connect(**_connection_settings())


def _checkout_live_connection(pool):
    """Return a live pooled connection, replacing sockets closed while idle (e.g. Neon scale-to-zero)."""
    connection = pool.getconn()
    if connection.closed != 0:
        pool.putconn(connection, close=True)
        return pool.getconn()
    try:
        with connection.cursor() as probe:
            probe.execute("SELECT 1;")
        connection.rollback()
        return connection
    except (psycopg2.OperationalError, psycopg2.InterfaceError):
        pool.putconn(connection, close=True)
        return pool.getconn()


@contextmanager
def get_cursor():
    """Yield a dict cursor inside one transaction.

    Commits when the block finishes, rolls back on any error, and always
    returns the connection to the pool.
    """
    pool = get_pool()
    connection = _checkout_live_connection(pool)
    broken = False
    try:
        with connection.cursor(cursor_factory=RealDictCursor) as cursor:
            yield cursor
        connection.commit()
    except psycopg2.OperationalError:
        broken = True
        raise
    except Exception:
        connection.rollback()
        raise
    finally:
        pool.putconn(connection, close=broken or connection.closed != 0)


def ensure_auth_schema():
    """Ensure workspaces, users, audit_events, and the read-only showcase viewer exist.

    Safe to run on every startup. The public demo viewer on Workspace 1 is kept
    read-only ('analyst') so canonical showcase data cannot be mutated publicly;
    interactive sessions clone isolated demo workspaces via /auth/demo-sandbox.
    """
    try:
        with get_cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS workspaces (
                    workspace_id SERIAL PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    slug VARCHAR(120) UNIQUE NOT NULL,
                    is_demo_sandbox BOOLEAN NOT NULL DEFAULT FALSE,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            cursor.execute(
                """
                INSERT INTO workspaces (workspace_id, name, slug, is_demo_sandbox)
                VALUES (1, 'CreamXEmirates', 'creamxemirates', FALSE)
                ON CONFLICT (slug) DO NOTHING;
                """
            )
            cursor.execute(
                """
                SELECT setval(
                    pg_get_serial_sequence('workspaces', 'workspace_id'),
                    COALESCE((SELECT MAX(workspace_id) FROM workspaces), 1)
                );
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id SERIAL PRIMARY KEY,
                    workspace_id INTEGER NOT NULL DEFAULT 1
                        REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
                    name VARCHAR(100) NOT NULL,
                    email VARCHAR(150) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    role VARCHAR(30) NOT NULL DEFAULT 'analyst',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_events (
                    event_id SERIAL PRIMARY KEY,
                    workspace_id INTEGER NOT NULL
                        REFERENCES workspaces(workspace_id) ON DELETE CASCADE,
                    actor_user_id INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
                    entity_type VARCHAR(40) NOT NULL,
                    entity_id INTEGER NOT NULL,
                    action VARCHAR(60) NOT NULL,
                    details JSONB NOT NULL DEFAULT '{}'::jsonb,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            cursor.execute(
                """
                INSERT INTO users (workspace_id, name, email, password_hash, role)
                VALUES (1, %s, %s, %s, 'analyst')
                ON CONFLICT (email) DO NOTHING;
                """,
                (DEMO_USER_NAME, DEMO_USER_EMAIL, hash_password(DEMO_USER_PASSWORD)),
            )
        logger.info("Workspace & auth schema verified; showcase viewer ensured (%s)", DEMO_USER_EMAIL)
    except Exception as exc:
        logger.warning("Could not verify auth schema at startup: %s", exc)
