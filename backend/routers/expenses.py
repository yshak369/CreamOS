from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth import require_owner
from ..database import get_cursor
from ..schemas import ExpenseCreate

router = APIRouter(tags=["expenses"])


@router.post("/expenses", dependencies=[Depends(require_owner)])
def create_expense(expense: ExpenseCreate):
    with get_cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO expenses (expense_date, category, amount, description)
            VALUES (COALESCE(%s, CURRENT_TIMESTAMP), %s, %s, %s)
            RETURNING expense_id;
            """,
            (
                expense.expense_date,
                expense.category,
                expense.amount,
                expense.description,
            ),
        )
        expense_id = cursor.fetchone()["expense_id"]

    return {"message": "Expense recorded successfully", "expense_id": expense_id}


@router.get("/expenses")
def get_expenses(
    limit: int | None = Query(default=None, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
):
    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT expense_id, expense_date, category, amount, description
            FROM expenses
            ORDER BY expense_date DESC
            LIMIT %s OFFSET %s;
            """,
            (limit, offset),
        )
        rows = cursor.fetchall()

    return {
        "expenses": [
            {**row, "amount": float(row["amount"])}
            for row in rows
        ]
    }


@router.delete("/expenses/{expense_id}", dependencies=[Depends(require_owner)])
def delete_expense(expense_id: int):
    with get_cursor() as cursor:
        cursor.execute(
            "DELETE FROM expenses WHERE expense_id = %s RETURNING expense_id;",
            (expense_id,),
        )
        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404, detail=f"Expense {expense_id} does not exist."
            )

    return {"message": "Expense deleted successfully", "expense_id": expense_id}
