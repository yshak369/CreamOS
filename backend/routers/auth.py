import logging

from fastapi import APIRouter, Depends, HTTPException, status

from ..auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from ..database import get_cursor
from ..schemas import UserLogin, UserRegister

logger = logging.getLogger("creamos.auth")

router = APIRouter(prefix="/auth", tags=["auth"])


def _auth_response(user_id, name, email, role):
    return {
        "access_token": create_access_token(
            user_id=user_id, email=email, role=role, name=name
        ),
        "token_type": "bearer",
        "user": {"user_id": user_id, "name": name, "email": email, "role": role},
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register_user(payload: UserRegister):
    name = payload.name
    email = payload.email.lower()

    if "@" not in email or "." not in email.split("@")[-1]:
        raise HTTPException(status_code=400, detail="Valid email is required")

    with get_cursor() as cursor:
        cursor.execute("SELECT user_id FROM users WHERE email = %s;", (email,))
        if cursor.fetchone() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists",
            )

        cursor.execute(
            """
            INSERT INTO users (name, email, password_hash, role)
            VALUES (%s, %s, %s, 'analyst')
            RETURNING user_id, role;
            """,
            (name, email, hash_password(payload.password)),
        )
        row = cursor.fetchone()

    logger.info("Registered new user user_id=%s email=%s", row["user_id"], email)
    return _auth_response(row["user_id"], name, email, row["role"])


@router.post("/login")
def login_user(payload: UserLogin):
    email = payload.email.lower()

    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT user_id, name, email, password_hash, role
            FROM users
            WHERE email = %s;
            """,
            (email,),
        )
        row = cursor.fetchone()

    if row is None or not verify_password(payload.password, row["password_hash"]):
        logger.warning("Failed login attempt for email=%s", email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    logger.info("User logged in user_id=%s email=%s", row["user_id"], row["email"])
    return _auth_response(row["user_id"], row["name"], row["email"], row["role"])


@router.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return {"user": current_user}
