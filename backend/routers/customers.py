from fastapi import APIRouter, Depends, Query

from ..auth import get_current_user, require_owner
from ..database import get_cursor
from ..schemas import CustomerCreate

router = APIRouter(tags=["customers"])


@router.post("/customers")
def create_customer(
    customer: CustomerCreate,
    current_user: dict = Depends(require_owner),
):
    with get_cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO customers (workspace_id, name, phone, address, pincode)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING customer_id;
            """,
            (
                current_user["workspace_id"],
                customer.name,
                customer.phone,
                customer.address,
                customer.pincode,
            ),
        )
        customer_id = cursor.fetchone()["customer_id"]

    return {
        "message": "Customer created successfully",
        "customer_id": customer_id,
    }


@router.get("/customers")
def get_customers(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: dict = Depends(get_current_user),
):
    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT customer_id, name, phone, address, pincode
            FROM customers
            WHERE workspace_id = %s
            ORDER BY customer_id DESC
            LIMIT %s OFFSET %s;
            """,
            (current_user["workspace_id"], limit, offset),
        )
        customers = cursor.fetchall()

    return {"customers": customers}
