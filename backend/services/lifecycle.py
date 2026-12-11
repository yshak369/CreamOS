"""Domain service layer for order lifecycle, payment reconciliation, audit events,
and isolated demo sandbox provisioning.
"""

from decimal import Decimal
import json
import uuid

from fastapi import HTTPException, status

from ..auth import hash_password
from ..schemas import EXCLUDED_ORDER_STATUSES, OrderStatus, PaymentStatus

CENT = Decimal("0.01")

ALLOWED_ORDER_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PLACED: {
        OrderStatus.CONFIRMED,
        OrderStatus.PROCESSING,
        OrderStatus.CANCELLED,
    },
    OrderStatus.CONFIRMED: {
        OrderStatus.PROCESSING,
        OrderStatus.SHIPPED,
        OrderStatus.CANCELLED,
    },
    OrderStatus.PROCESSING: {
        OrderStatus.SHIPPED,
        OrderStatus.CANCELLED,
    },
    OrderStatus.SHIPPED: {
        OrderStatus.DELIVERED,
        OrderStatus.RTO,
        OrderStatus.RETURNED,
    },
    OrderStatus.DELIVERED: {
        OrderStatus.RETURNED,
        OrderStatus.REFUNDED,
    },
    OrderStatus.RETURNED: {
        OrderStatus.REFUNDED,
    },
    OrderStatus.RTO: {
        OrderStatus.REFUNDED,
    },
    OrderStatus.CANCELLED: {
        OrderStatus.REFUNDED,
    },
    OrderStatus.REFUNDED: set(),
}


def allowed_next_statuses(current_status: str) -> list[str]:
    current = OrderStatus(current_status)
    return sorted(s.value for s in ALLOWED_ORDER_TRANSITIONS.get(current, set()))


def validate_order_transition(current_status: str, target_status: OrderStatus) -> None:
    """Enforce valid order fulfillment state transitions."""
    current = OrderStatus(current_status)
    if current == target_status:
        return

    allowed = ALLOWED_ORDER_TRANSITIONS.get(current, set())
    if target_status not in allowed:
        allowed_text = (
            ", ".join(sorted(s.value for s in allowed)) if allowed else "none (terminal state)"
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Cannot transition order from '{current.value}' to "
                f"'{target_status.value}'. Allowed next statuses: {allowed_text}."
            ),
        )


def record_audit_event(
    cursor,
    *,
    workspace_id: int,
    actor_user_id: int | None,
    entity_type: str,
    entity_id: int,
    action: str,
    details: dict | None = None,
) -> None:
    """Persist an audit log row inside the active database transaction."""
    safe_actor = None
    if actor_user_id is not None:
        cursor.execute(
            "SELECT 1 FROM users WHERE user_id = %s;",
            (actor_user_id,),
        )
        if cursor.fetchone() is not None:
            safe_actor = actor_user_id

    cursor.execute(
        """
        INSERT INTO audit_events (
            workspace_id, actor_user_id, entity_type, entity_id, action, details
        )
        VALUES (%s, %s, %s, %s, %s, %s::jsonb);
        """,
        (
            workspace_id,
            safe_actor,
            entity_type,
            entity_id,
            action,
            json.dumps(details or {}),
        ),
    )


def insert_payment_row(cursor, order_id: int, payment) -> int:
    cursor.execute(
        """
        INSERT INTO payments (
            order_id, amount, payment_method, payment_status,
            gateway, transaction_id, gateway_fee
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        RETURNING payment_id;
        """,
        (
            order_id,
            payment.amount,
            payment.payment_method,
            payment.payment_status.value,
            payment.gateway,
            payment.transaction_id,
            payment.gateway_fee,
        ),
    )
    return cursor.fetchone()["payment_id"]


def reconcile_and_record_payment(
    cursor,
    *,
    workspace_id: int,
    actor_user_id: int | None,
    payment,
) -> dict:
    """Record a payment with strict order-total reconciliation.

    Prevents partial payments from marking an order fully Paid, blocks
    duplicate/overpayment settlements, and keeps refunds bounded by net paid.
    """
    cursor.execute(
        """
        SELECT order_id, order_status, payment_status
        FROM orders
        WHERE order_id = %s AND workspace_id = %s
        FOR UPDATE;
        """,
        (payment.order_id, workspace_id),
    )
    order_row = cursor.fetchone()
    if order_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order {payment.order_id} does not exist.",
        )

    cursor.execute(
        """
        SELECT COALESCE(
            SUM(quantity * unit_price - discount_amount), 0
        ) AS order_total
        FROM order_items
        WHERE order_id = %s;
        """,
        (payment.order_id,),
    )
    order_total = Decimal(str(cursor.fetchone()["order_total"])).quantize(CENT)

    cursor.execute(
        """
        SELECT
            COALESCE(SUM(amount) FILTER (WHERE payment_status = 'Paid'), 0) AS paid_total,
            COALESCE(SUM(amount) FILTER (WHERE payment_status = 'Refunded'), 0) AS refunded_total
        FROM payments
        WHERE order_id = %s;
        """,
        (payment.order_id,),
    )
    totals = cursor.fetchone()
    net_paid = (
        Decimal(str(totals["paid_total"])) - Decimal(str(totals["refunded_total"]))
    ).quantize(CENT)
    amount = Decimal(str(payment.amount)).quantize(CENT)

    new_net_paid = net_paid
    new_order_payment_status = order_row["payment_status"]

    if payment.payment_status == PaymentStatus.PAID:
        if order_row["order_status"] in EXCLUDED_ORDER_STATUSES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Cannot record a paid payment for order in status "
                    f"'{order_row['order_status']}'."
                ),
            )
        if amount <= Decimal("0.00"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Paid payment amount must be greater than zero.",
            )
        remaining = (order_total - net_paid).quantize(CENT)
        if remaining <= Decimal("0.00"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Order is already fully paid.",
            )
        if amount > remaining:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Payment exceeds remaining balance due (₹{remaining:.2f}).",
            )

        new_net_paid = (net_paid + amount).quantize(CENT)
        new_order_payment_status = (
            PaymentStatus.PAID.value
            if new_net_paid == order_total
            else PaymentStatus.PARTIALLY_PAID.value
        )

    elif payment.payment_status == PaymentStatus.REFUNDED:
        if amount <= Decimal("0.00"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Refund amount must be greater than zero.",
            )
        if amount > net_paid:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Refund exceeds settled amount (₹{net_paid:.2f}).",
            )
        new_net_paid = (net_paid - amount).quantize(CENT)
        new_order_payment_status = (
            PaymentStatus.REFUNDED.value
            if new_net_paid == Decimal("0.00")
            else PaymentStatus.PARTIALLY_PAID.value
        )

    payment_id = insert_payment_row(cursor, payment.order_id, payment)

    if new_order_payment_status != order_row["payment_status"]:
        cursor.execute(
            "UPDATE orders SET payment_status = %s WHERE order_id = %s;",
            (new_order_payment_status, payment.order_id),
        )

    remaining_after = max(Decimal("0.00"), (order_total - new_net_paid).quantize(CENT))
    record_audit_event(
        cursor,
        workspace_id=workspace_id,
        actor_user_id=actor_user_id,
        entity_type="payment",
        entity_id=payment_id,
        action=f"payment_{payment.payment_status.value.lower().replace(' ', '_')}",
        details={
            "order_id": payment.order_id,
            "amount": float(amount),
            "net_paid": float(new_net_paid),
            "order_total": float(order_total),
            "order_payment_status": new_order_payment_status,
        },
    )

    return {
        "message": "Payment recorded successfully",
        "payment_id": payment_id,
        "order_total": float(order_total),
        "net_paid": float(new_net_paid),
        "remaining_balance": float(remaining_after),
        "order_payment_status": new_order_payment_status,
    }


def provision_demo_sandbox(cursor, source_workspace_id: int = 1) -> dict:
    """Clone the canonical showcase workspace into an isolated ephemeral sandbox.

    Purges expired sandboxes (>24h old) so public interactive sessions never
    corrupt the canonical showcase dataset inspected by interviewers.
    """
    cursor.execute(
        """
        DELETE FROM workspaces
        WHERE is_demo_sandbox = TRUE
          AND created_at < CURRENT_TIMESTAMP - INTERVAL '24 hours';
        """
    )

    sandbox_token = uuid.uuid4().hex[:8]
    workspace_name = f"CreamOS Sandbox ({sandbox_token})"
    slug = f"demo-sandbox-{sandbox_token}"

    cursor.execute(
        """
        INSERT INTO workspaces (name, slug, is_demo_sandbox)
        VALUES (%s, %s, TRUE)
        RETURNING workspace_id;
        """,
        (workspace_name, slug),
    )
    new_wid = cursor.fetchone()["workspace_id"]

    # Clone products
    cursor.execute(
        """
        SELECT product_id, name, selling_price, cost_price
        FROM products
        WHERE workspace_id = %s
        ORDER BY product_id;
        """,
        (source_workspace_id,),
    )
    product_map: dict[int, int] = {}
    for row in cursor.fetchall():
        cursor.execute(
            """
            INSERT INTO products (workspace_id, name, selling_price, cost_price)
            VALUES (%s, %s, %s, %s)
            RETURNING product_id;
            """,
            (new_wid, row["name"], row["selling_price"], row["cost_price"]),
        )
        product_map[row["product_id"]] = cursor.fetchone()["product_id"]

    # Clone customers
    cursor.execute(
        """
        SELECT customer_id, name, phone, address, pincode
        FROM customers
        WHERE workspace_id = %s
        ORDER BY customer_id;
        """,
        (source_workspace_id,),
    )
    customer_map: dict[int, int] = {}
    for row in cursor.fetchall():
        cursor.execute(
            """
            INSERT INTO customers (workspace_id, name, phone, address, pincode)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING customer_id;
            """,
            (new_wid, row["name"], row["phone"], row["address"], row["pincode"]),
        )
        customer_map[row["customer_id"]] = cursor.fetchone()["customer_id"]

    # Clone orders, order_items, and payments
    cursor.execute(
        """
        SELECT order_id, customer_id, order_date, source, payment_method,
               payment_status, order_status, shipping_cost
        FROM orders
        WHERE workspace_id = %s
        ORDER BY order_id;
        """,
        (source_workspace_id,),
    )
    order_map: dict[int, int] = {}
    for row in cursor.fetchall():
        mapped_customer = customer_map.get(row["customer_id"])
        if mapped_customer is None:
            continue
        cursor.execute(
            """
            INSERT INTO orders (
                workspace_id, customer_id, order_date, source,
                payment_method, payment_status, order_status, shipping_cost
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING order_id;
            """,
            (
                new_wid,
                mapped_customer,
                row["order_date"],
                row["source"],
                row["payment_method"],
                row["payment_status"],
                row["order_status"],
                row["shipping_cost"],
            ),
        )
        order_map[row["order_id"]] = cursor.fetchone()["order_id"]

    if order_map:
        cursor.execute(
            """
            SELECT order_id, product_id, quantity, unit_price, unit_cost, discount_amount
            FROM order_items
            WHERE order_id = ANY(%s)
            ORDER BY order_item_id;
            """,
            (list(order_map.keys()),),
        )
        for row in cursor.fetchall():
            new_oid = order_map.get(row["order_id"])
            new_pid = product_map.get(row["product_id"])
            if new_oid is None or new_pid is None:
                continue
            cursor.execute(
                """
                INSERT INTO order_items (
                    order_id, product_id, quantity, unit_price, unit_cost, discount_amount
                )
                VALUES (%s, %s, %s, %s, %s, %s);
                """,
                (
                    new_oid,
                    new_pid,
                    row["quantity"],
                    row["unit_price"],
                    row["unit_cost"],
                    row["discount_amount"],
                ),
            )

        cursor.execute(
            """
            SELECT order_id, amount, payment_method, payment_status,
                   gateway, transaction_id, gateway_fee
            FROM payments
            WHERE order_id = ANY(%s)
            ORDER BY payment_id;
            """,
            (list(order_map.keys()),),
        )
        for row in cursor.fetchall():
            new_oid = order_map.get(row["order_id"])
            if new_oid is None:
                continue
            cursor.execute(
                """
                INSERT INTO payments (
                    order_id, amount, payment_method, payment_status,
                    gateway, transaction_id, gateway_fee
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s);
                """,
                (
                    new_oid,
                    row["amount"],
                    row["payment_method"],
                    row["payment_status"],
                    row["gateway"],
                    row["transaction_id"],
                    row["gateway_fee"],
                ),
            )

    # Clone expenses
    cursor.execute(
        """
        SELECT expense_date, category, amount, description
        FROM expenses
        WHERE workspace_id = %s
        ORDER BY expense_id;
        """,
        (source_workspace_id,),
    )
    for row in cursor.fetchall():
        cursor.execute(
            """
            INSERT INTO expenses (workspace_id, expense_date, category, amount, description)
            VALUES (%s, %s, %s, %s, %s);
            """,
            (
                new_wid,
                row["expense_date"],
                row["category"],
                row["amount"],
                row["description"],
            ),
        )

    # Create ephemeral owner account scoped exclusively to this sandbox workspace
    sandbox_email = f"sandbox-{sandbox_token}@demo.creamos.io"
    sandbox_name = "Sandbox Owner"
    cursor.execute(
        """
        INSERT INTO users (workspace_id, name, email, password_hash, role)
        VALUES (%s, %s, %s, %s, 'owner')
        RETURNING user_id;
        """,
        (new_wid, sandbox_name, sandbox_email, hash_password(uuid.uuid4().hex)),
    )
    user_id = cursor.fetchone()["user_id"]

    return {
        "user_id": user_id,
        "workspace_id": new_wid,
        "workspace_name": workspace_name,
        "is_demo_sandbox": True,
        "name": sandbox_name,
        "email": sandbox_email,
        "role": "owner",
    }
