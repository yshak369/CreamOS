import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException, status

from ..auth import (
    create_access_token,
    get_current_user,
    hash_password,
    require_owner,
    verify_password,
)
from ..database import get_cursor
from ..rate_limit import auth_rate_limit
from ..schemas import UserLogin, UserRegister, WorkspaceMemberCreate
from ..services.lifecycle import provision_demo_sandbox

logger = logging.getLogger("creamos.auth")

router = APIRouter(prefix="/auth", tags=["auth"])


def _auth_response(
    *,
    user_id: int,
    name: str,
    email: str,
    role: str,
    workspace_id: int,
    workspace_name: str,
    is_demo_sandbox: bool = False,
):
    return {
        "access_token": create_access_token(
            user_id=user_id,
            email=email,
            role=role,
            name=name,
            workspace_id=workspace_id,
            workspace_name=workspace_name,
            is_demo_sandbox=is_demo_sandbox,
        ),
        "token_type": "bearer",
        "user": {
            "user_id": user_id,
            "workspace_id": workspace_id,
            "workspace_name": workspace_name,
            "is_demo_sandbox": is_demo_sandbox,
            "name": name,
            "email": email,
            "role": role,
        },
    }


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(auth_rate_limit)],
)
def register_user(payload: UserRegister):
    """Create a new user inside their own isolated workspace (tenant boundary)."""
    name = payload.name
    email = payload.email.lower()
    workspace_name = payload.workspace_name or f"{name}'s Workspace"
    workspace_slug = f"ws-{uuid.uuid4().hex[:10]}"

    with get_cursor() as cursor:
        cursor.execute("SELECT user_id FROM users WHERE email = %s;", (email,))
        if cursor.fetchone() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists",
            )

        cursor.execute(
            """
            INSERT INTO workspaces (name, slug, is_demo_sandbox)
            VALUES (%s, %s, FALSE)
            RETURNING workspace_id;
            """,
            (workspace_name, workspace_slug),
        )
        workspace_id = cursor.fetchone()["workspace_id"]

        cursor.execute(
            """
            INSERT INTO users (workspace_id, name, email, password_hash, role)
            VALUES (%s, %s, %s, %s, 'owner')
            RETURNING user_id, role;
            """,
            (workspace_id, name, email, hash_password(payload.password)),
        )
        row = cursor.fetchone()

    logger.info(
        "Registered user_id=%s email=%s workspace_id=%s",
        row["user_id"],
        email,
        workspace_id,
    )
    return _auth_response(
        user_id=row["user_id"],
        name=name,
        email=email,
        role=row["role"],
        workspace_id=workspace_id,
        workspace_name=workspace_name,
        is_demo_sandbox=False,
    )


@router.post("/users", status_code=status.HTTP_201_CREATED)
def add_workspace_member(
    payload: WorkspaceMemberCreate,
    current_user: dict = Depends(require_owner),
):
    """Allow a workspace owner to provision an analyst or co-owner in their workspace."""
    email = payload.email.lower()
    workspace_id = current_user["workspace_id"]

    with get_cursor() as cursor:
        cursor.execute("SELECT user_id FROM users WHERE email = %s;", (email,))
        if cursor.fetchone() is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists",
            )

        cursor.execute(
            """
            INSERT INTO users (workspace_id, name, email, password_hash, role)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING user_id, role;
            """,
            (
                workspace_id,
                payload.name,
                email,
                hash_password(payload.password),
                payload.role,
            ),
        )
        row = cursor.fetchone()

    return {
        "message": "Workspace member created successfully",
        "user": {
            "user_id": row["user_id"],
            "workspace_id": workspace_id,
            "name": payload.name,
            "email": email,
            "role": row["role"],
        },
    }


@router.post("/login", dependencies=[Depends(auth_rate_limit)])
def login_user(payload: UserLogin):
    email = payload.email.lower()

    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT
                u.user_id,
                u.workspace_id,
                u.name,
                u.email,
                u.password_hash,
                u.role,
                w.name AS workspace_name,
                w.is_demo_sandbox
            FROM users u
            JOIN workspaces w ON w.workspace_id = u.workspace_id
            WHERE u.email = %s;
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

    logger.info(
        "User logged in user_id=%s workspace_id=%s role=%s",
        row["user_id"],
        row["workspace_id"],
        row["role"],
    )
    return _auth_response(
        user_id=row["user_id"],
        name=row["name"],
        email=row["email"],
        role=row["role"],
        workspace_id=row["workspace_id"],
        workspace_name=row["workspace_name"],
        is_demo_sandbox=row["is_demo_sandbox"],
    )


@router.post(
    "/demo-sandbox",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(auth_rate_limit)],
)
def start_demo_sandbox():
    """Provision an isolated ephemeral sandbox cloned from the canonical showcase.

    Allows interviewers to test order creation, payment settlement, status
    transitions, and expense mutations without polluting the canonical showcase.
    """
    with get_cursor() as cursor:
        sandbox = provision_demo_sandbox(cursor, source_workspace_id=1)

    logger.info(
        "Provisioned demo sandbox workspace_id=%s user_id=%s",
        sandbox["workspace_id"],
        sandbox["user_id"],
    )
    return _auth_response(**sandbox)


@router.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    return {"user": current_user}
