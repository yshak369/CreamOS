from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth import get_current_user, require_owner
from ..database import get_cursor
from ..schemas import OrderCreate, OrderStatus, OrderStatusUpdate, PaymentStatus
from ..services.lifecycle import (
    allowed_next_statuses,
    insert_payment_row,
    record_audit_event,
    validate_order_transition,
)

router = APIRouter(tags=["orders"])

CENT = Decimal("0.01")


@router.post("/orders")
def create_order(
    order: OrderCreate,
    current_user: dict = Depends(require_owner),
):
    workspace_id = current_user["workspace_id"]

    # A paid order must come with its payment record.
    if order.payment is None and order.payment_status == PaymentStatus.PAID:
        raise HTTPException(
            status_code=400,
            detail="A payment record is required for paid orders.",
        )

    with get_cursor() as cursor:
        cursor.execute(
            "SELECT 1 FROM customers WHERE customer_id = %s AND workspace_id = %s;",
            (order.customer_id, workspace_id),
        )
        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=400,
                detail=f"Customer {order.customer_id} does not exist.",
            )

        # Look up workspace products so missing prices can default to the catalogue.
        product_ids = sorted({item.product_id for item in order.items})
        cursor.execute(
            """
            SELECT product_id, selling_price, cost_price
            FROM products
            WHERE workspace_id = %s AND product_id = ANY(%s);
            """,
            (workspace_id, product_ids),
        )
        catalogue = {row["product_id"]: row for row in cursor.fetchall()}

        missing = [pid for pid in product_ids if pid not in catalogue]
        if missing:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown product id(s): {missing}",
            )

        lines = []
        for item in order.items:
            product = catalogue[item.product_id]
            unit_price = (
                item.unit_price
                if item.unit_price is not None
                else product["selling_price"]
            )
            unit_cost = (
                item.unit_cost
                if item.unit_cost is not None
                else product["cost_price"]
            )
            line_total = item.quantity * unit_price
            if item.discount_amount > line_total:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"Discount for product {item.product_id} is larger "
                        "than the line total."
                    ),
                )
            lines.append((item, unit_price, unit_cost, line_total))

        expected_amount = sum(
            (line_total - item.discount_amount
             for item, _, _, line_total in lines),
            Decimal("0"),
        ).quantize(CENT)

        if (
            order.payment is not None
            and order.payment.payment_status == PaymentStatus.PAID
            and order.payment.amount.quantize(CENT) != expected_amount
        ):
            raise HTTPException(
                status_code=400,
                detail=f"Incorrect payment amount. Expected ₹{expected_amount:.2f}",
            )

        order_payment_status = (
            order.payment.payment_status
            if order.payment is not None
            else order.payment_status
        )

        cursor.execute(
            """
            INSERT INTO orders (
                workspace_id, customer_id, source, payment_method,
                payment_status, order_status, shipping_cost
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING order_id;
            """,
            (
                workspace_id,
                order.customer_id,
                order.source,
                order.payment_method,
                order_payment_status.value,
                order.order_status.value,
                order.shipping_cost,
            ),
        )
        order_id = cursor.fetchone()["order_id"]

        for item, unit_price, unit_cost, _ in lines:
            cursor.execute(
                """
                INSERT INTO order_items (
                    order_id, product_id, quantity,
                    unit_price, unit_cost, discount_amount
                )
                VALUES (%s, %s, %s, %s, %s, %s);
                """,
                (
                    order_id,
                    item.product_id,
                    item.quantity,
                    unit_price,
                    unit_cost,
                    item.discount_amount,
                ),
            )

        payment_id = None
        if order.payment is not None:
            payment_id = insert_payment_row(cursor, order_id, order.payment)

        record_audit_event(
            cursor,
            workspace_id=workspace_id,
            actor_user_id=current_user.get("user_id"),
            entity_type="order",
            entity_id=order_id,
            action="order_created",
            details={
                "source": order.source,
                "order_status": order.order_status.value,
                "payment_status": order_payment_status.value,
                "order_total": float(expected_amount),
            },
        )

    return {
        "message": "Order created successfully",
        "order_id": order_id,
        "items_added": len(order.items),
        "order_total": float(expected_amount),
        "payment_id": payment_id,
    }


@router.patch("/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    current_user: dict = Depends(require_owner),
):
    workspace_id = current_user["workspace_id"]
    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT order_id, order_status
            FROM orders
            WHERE order_id = %s AND workspace_id = %s
            FOR UPDATE;
            """,
            (order_id, workspace_id),
        )
        existing = cursor.fetchone()
        if existing is None:
            raise HTTPException(
                status_code=404, detail=f"Order {order_id} does not exist."
            )

        previous_status = existing["order_status"]
        validate_order_transition(previous_status, payload.order_status)

        cursor.execute(
            """
            UPDATE orders
            SET order_status = %s
            WHERE order_id = %s AND workspace_id = %s
            RETURNING order_id, order_status;
            """,
            (payload.order_status.value, order_id, workspace_id),
        )
        row = cursor.fetchone()

        if previous_status != row["order_status"]:
            record_audit_event(
                cursor,
                workspace_id=workspace_id,
                actor_user_id=current_user.get("user_id"),
                entity_type="order",
                entity_id=order_id,
                action="order_status_changed",
                details={
                    "from": previous_status,
                    "to": row["order_status"],
                },
            )

    return {
        "message": "Order status updated successfully",
        "order_id": row["order_id"],
        "previous_status": previous_status,
        "order_status": row["order_status"],
        "allowed_next_statuses": allowed_next_statuses(row["order_status"]),
    }


@router.get("/orders")
def get_orders(
    order_status: OrderStatus | None = Query(default=None),
    source: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: dict = Depends(get_current_user),
):
    filters = ["o.workspace_id = %s"]
    params: list = [current_user["workspace_id"]]

    if order_status is not None:
        filters.append("o.order_status = %s")
        params.append(order_status.value)
    if source is not None and source.strip():
        filters.append("LOWER(o.source) = LOWER(%s)")
        params.append(source.strip())

    where_clause = f"WHERE {' AND '.join(filters)}"
    params.extend([limit, offset])

    with get_cursor() as cursor:
        cursor.execute(
            f"""
            WITH payment_totals AS (
                SELECT
                    p.order_id,
                    COALESCE(SUM(p.amount) FILTER (WHERE p.payment_status = 'Paid'), 0)
                    - COALESCE(SUM(p.amount) FILTER (WHERE p.payment_status = 'Refunded'), 0) AS net_paid
                FROM payments p
                GROUP BY p.order_id
            )
            SELECT
                o.order_id,
                o.order_date,
                o.customer_id,
                c.name AS customer,
                o.source,
                o.payment_method,
                o.payment_status,
                o.order_status,
                o.shipping_cost,
                COALESCE(SUM(oi.quantity), 0) AS units,
                COALESCE(
                    SUM(oi.quantity * oi.unit_price - oi.discount_amount), 0
                ) AS order_total,
                COALESCE(pt.net_paid, 0) AS net_paid
            FROM orders o
            JOIN customers c ON c.customer_id = o.customer_id
            LEFT JOIN order_items oi ON oi.order_id = o.order_id
            LEFT JOIN payment_totals pt ON pt.order_id = o.order_id
            {where_clause}
            GROUP BY o.order_id, c.name, pt.net_paid
            ORDER BY o.order_id DESC
            LIMIT %s OFFSET %s;
            """,
            tuple(params),
        )
        rows = cursor.fetchall()

    orders_list = []
    for row in rows:
        order_total = float(row["order_total"])
        net_paid = float(row["net_paid"])
        orders_list.append(
            {
                **row,
                "shipping_cost": float(row["shipping_cost"] or 0),
                "units": int(row["units"]),
                "order_total": order_total,
                "net_paid": net_paid,
                "remaining_balance": round(max(0.0, order_total - net_paid), 2),
                "allowed_next_statuses": allowed_next_statuses(row["order_status"]),
            }
        )

    return {"orders": orders_list}
