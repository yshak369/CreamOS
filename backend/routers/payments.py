from fastapi import APIRouter, Depends, Query

from ..auth import get_current_user, require_owner
from ..database import get_cursor
from ..schemas import PaymentCreate
from ..services.lifecycle import insert_payment_row, reconcile_and_record_payment

router = APIRouter(tags=["payments"])

# Keep import compatibility for callers importing insert_payment.
insert_payment = insert_payment_row


@router.post("/payments")
def create_payment(
    payment: PaymentCreate,
    current_user: dict = Depends(require_owner),
):
    with get_cursor() as cursor:
        return reconcile_and_record_payment(
            cursor,
            workspace_id=current_user["workspace_id"],
            actor_user_id=current_user.get("user_id"),
            payment=payment,
        )


@router.get("/payments")
def get_payments(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: dict = Depends(get_current_user),
):
    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT
                p.payment_id, p.order_id, p.amount, p.payment_method,
                p.payment_status, p.gateway, p.transaction_id, p.gateway_fee
            FROM payments p
            JOIN orders o ON o.order_id = p.order_id
            WHERE o.workspace_id = %s
            ORDER BY p.payment_id
            LIMIT %s OFFSET %s;
            """,
            (current_user["workspace_id"], limit, offset),
        )
        rows = cursor.fetchall()

    return [
        {
            **row,
            "amount": float(row["amount"]),
            "gateway_fee": float(row["gateway_fee"] or 0),
        }
        for row in rows
    ]
