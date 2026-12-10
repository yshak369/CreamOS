from fastapi import APIRouter, Depends, HTTPException, Query
from psycopg2 import errors

from ..auth import require_owner
from ..database import get_cursor
from ..schemas import ProductCreate, ProductUpdate

router = APIRouter(tags=["products"])


@router.post("/products", dependencies=[Depends(require_owner)])
def create_product(product: ProductCreate):
    with get_cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO products (name, selling_price, cost_price)
            VALUES (%s, %s, %s)
            RETURNING product_id;
            """,
            (product.name, product.selling_price, product.cost_price),
        )
        product_id = cursor.fetchone()["product_id"]

    return {"message": "Product created successfully", "product_id": product_id}


@router.get("/products")
def get_products(
    limit: int | None = Query(default=None, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
):
    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT product_id, name, selling_price, cost_price
            FROM products
            ORDER BY product_id DESC
            LIMIT %s OFFSET %s;
            """,
            (limit, offset),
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


@router.patch("/products/{product_id}", dependencies=[Depends(require_owner)])
def update_product(product_id: int, payload: ProductUpdate):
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

    values.append(product_id)
    with get_cursor() as cursor:
        cursor.execute(
            f"""
            UPDATE products
            SET {", ".join(updates)}
            WHERE product_id = %s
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


@router.delete("/products/{product_id}", dependencies=[Depends(require_owner)])
def delete_product(product_id: int):
    try:
        with get_cursor() as cursor:
            cursor.execute(
                "DELETE FROM products WHERE product_id = %s RETURNING product_id;",
                (product_id,),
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
