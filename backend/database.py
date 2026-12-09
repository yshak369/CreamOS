import logging
import os

import psycopg2
from dotenv import load_dotenv

from .auth import DEMO_USER_EMAIL, DEMO_USER_NAME, DEMO_USER_PASSWORD, hash_password

load_dotenv()

logger = logging.getLogger("creamos.database")


def get_connection():
    """Open a PostgreSQL connection using DATABASE_URL or individual DB_* variables."""
    database_url = os.getenv("DATABASE_URL")
    if database_url:
        return psycopg2.connect(database_url)

    return psycopg2.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
    )


def ensure_auth_schema() -> None:
    """Ensure the users table and seeded demo owner exist for JWT login."""
    connection = None
    cursor = None
    try:
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                user_id SERIAL PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                email VARCHAR(150) UNIQUE NOT NULL,
                password_hash VARCHAR(255) NOT NULL,
                role VARCHAR(30) NOT NULL DEFAULT 'owner',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        demo_hash = hash_password(DEMO_USER_PASSWORD)
        cursor.execute(
            """
            INSERT INTO users (name, email, password_hash, role)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (email) DO NOTHING;
            """,
            (DEMO_USER_NAME, DEMO_USER_EMAIL, demo_hash, "owner"),
        )
        connection.commit()
        logger.info("Auth schema verified and demo user ensured (%s)", DEMO_USER_EMAIL)
    except Exception as exc:
        if connection is not None:
            connection.rollback()
        logger.warning("Could not verify auth schema at startup: %s", exc)
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()
