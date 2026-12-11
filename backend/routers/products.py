from fastapi import APIRouter, Depends, HTTPException, Query
from psycopg2 import errors

from ..auth import get_current_user, require_owner
from ..database import get_cursor
from ..schemas import ProductCreate, ProductUpdate

router = APIRouter(tags=["products"])


@router.post("/products")
def create_product(
    product: ProductCreate,
    current_user: dict = Depends(require_owner),
):
    with get_cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO products (workspace_id, name, selling_price, cost_price)
            VALUES (%s, %s, %s, %s)
            RETURNING product_id;
            """,
            (
                current_user["workspace_id"],
                product.name,
                product.selling_price,
                product.cost_price,
            ),
        )
        product_id = cursor.fetchone()["product_id"]

    return {"message": "Product created successfully", "product_id": product_id}


@router.get("/products")
def get_products(
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: dict = Depends(get_current_user),
):
    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT product_id, name, selling_price, cost_price
            FROM products
            WHERE workspace_id = %s
            ORDER BY product_id DESC
            LIMIT %s OFFSET %s;
            """,
            (current_user["workspace_id"], limit, offset),
        )
        rows = cursor.fetchall()

    return {
        "products": [
            {
                "product_id": row["product_id"],
                "name": row["name"],
                "selling_price": float(row["selling_price"]),
                "cost_price": float(row["cost_price"]),
            }
            for row in rows
        ]
    }


@router.patch("/products/{product_id}")
def update_product(
    product_id: int,
    payload: ProductUpdate,
    current_user: dict = Depends(require_owner),
):
    updates = []
    values = []
    if payload.name is not None:
        updates.append("name = %s")
        values.append(payload.name)
    if payload.selling_price is not None:
        updates.append("selling_price = %s")
        values.append(payload.selling_price)
    if payload.cost_price is not None:
        updates.append("cost_price = %s")
        values.append(payload.cost_price)

    if not updates:
        raise HTTPException(status_code=400, detail="No fields provided to update.")

    values.extend([product_id, current_user["workspace_id"]])
    with get_cursor() as cursor:
        cursor.execute(
            f"""
            UPDATE products
            SET {", ".join(updates)}
            WHERE product_id = %s AND workspace_id = %s
            RETURNING product_id, name, selling_price, cost_price;
            """,
            tuple(values),
        )
        row = cursor.fetchone()
        if row is None:
            raise HTTPException(
                status_code=404, detail=f"Product {product_id} does not exist."
            )

    return {
        "message": "Product updated successfully",
        "product": {
            "product_id": row["product_id"],
            "name": row["name"],
            "selling_price": float(row["selling_price"]),
            "cost_price": float(row["cost_price"]),
        },
    }


@router.delete("/products/{product_id}")
def delete_product(
    product_id: int,
    current_user: dict = Depends(require_owner),
):
    try:
        with get_cursor() as cursor:
            cursor.execute(
                """
                DELETE FROM products
                WHERE product_id = %s AND workspace_id = %s
                RETURNING product_id;
                """,
                (product_id, current_user["workspace_id"]),
            )
            if cursor.fetchone() is None:
                raise HTTPException(
                    status_code=404, detail=f"Product {product_id} does not exist."
                )
    except errors.ForeignKeyViolation as exc:
        raise HTTPException(
            status_code=409,
            detail="Cannot delete a product that is referenced by existing orders.",
        ) from exc

    return {"message": "Product deleted successfully", "product_id": product_id}
