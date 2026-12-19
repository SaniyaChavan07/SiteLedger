from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AdminUser
from app.services.pdf_service import generate_expense_invoice, generate_payment_receipt

router = APIRouter(prefix="/api/v1/expenses", tags=["PDF Documents"])


@router.get("/{expense_id}/invoice/pdf")
def expense_invoice_pdf(
    expense_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        admin_name = getattr(_admin, "full_name", "") or ""
        pdf = generate_expense_invoice(db, expense_id, generated_by_name=admin_name)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="expense-invoice-{expense_id}.pdf"'},
    )


@router.get("/{expense_id}/payments/{payment_id}/receipt/pdf")
def payment_receipt_pdf(
    expense_id: int,
    payment_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    try:
        admin_name = getattr(_admin, "full_name", "") or ""
        pdf = generate_payment_receipt(db, expense_id, payment_id, generated_by_name=admin_name)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return Response(
        content=pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="payment-receipt-{payment_id}.pdf"'},
    )
