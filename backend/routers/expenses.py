from fastapi import APIRouter, Depends, HTTPException, Query

from ..auth import get_current_user, require_owner
from ..database import get_cursor
from ..schemas import ExpenseCreate

router = APIRouter(tags=["expenses"])


@router.post("/expenses")
def create_expense(
    expense: ExpenseCreate,
    current_user: dict = Depends(require_owner),
):
    with get_cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO expenses (workspace_id, expense_date, category, amount, description)
            VALUES (%s, COALESCE(%s, CURRENT_TIMESTAMP), %s, %s, %s)
            RETURNING expense_id;
            """,
            (
                current_user["workspace_id"],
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
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: dict = Depends(get_current_user),
):
    with get_cursor() as cursor:
        cursor.execute(
            """
            SELECT expense_id, expense_date, category, amount, description
            FROM expenses
            WHERE workspace_id = %s
            ORDER BY expense_date DESC
            LIMIT %s OFFSET %s;
            """,
            (current_user["workspace_id"], limit, offset),
        )
        rows = cursor.fetchall()

    return {
        "expenses": [
            {**row, "amount": float(row["amount"])}
            for row in rows
        ]
    }


@router.delete("/expenses/{expense_id}")
def delete_expense(
    expense_id: int,
    current_user: dict = Depends(require_owner),
):
    with get_cursor() as cursor:
        cursor.execute(
            """
            DELETE FROM expenses
            WHERE expense_id = %s AND workspace_id = %s
            RETURNING expense_id;
            """,
            (expense_id, current_user["workspace_id"]),
        )
        if cursor.fetchone() is None:
            raise HTTPException(
                status_code=404, detail=f"Expense {expense_id} does not exist."
            )

    return {"message": "Expense deleted successfully", "expense_id": expense_id}
