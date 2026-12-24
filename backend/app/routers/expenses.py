import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AdminUser
from app.models import (
    Expense,
    ExpenseCategory,
    ExpenseItem,
    Site,
    Supplier,
    ApprovalStatus,
)
from app.schemas.expenses import (
    AdminExpenseOut,
    ExpenseCreate,
    ExpenseItemIn,
    ExpenseUpdate,
)
from app.schemas.pagination import PaginatedResponse
from app.services.financial import derive_payment_status, get_outstanding, get_total_paid
from app.services import audit_service
from app.services.pagination import (
    PageParams,
    SortSpec,
    get_page_params,
    paginate,
)

router = APIRouter(prefix="/api/v1/expenses", tags=["Expenses"])

_ADMIN_EXPENSE_SORT = {
    "created_at": Expense.created_at,
    "approval_status": Expense.approval_status,
    "id": Expense.id,
    "total_amount": Expense.total_amount,
}


def _get_sort_spec(
    sort: str | None = Query(None, description="Sort field alias"),
    order: str = Query("asc", pattern="^(asc|desc)$", description="Sort direction"),
) -> SortSpec:
    return SortSpec(sort=sort, order=order)


def _generate_expense_number() -> str:
    return f"EXP-{uuid.uuid4().hex[:8].upper()}"


def _calc_totals(
    items_data: list,
    additional_charges: Decimal,
) -> tuple[Decimal, Decimal]:
    """Return (subtotal, total_amount). All arithmetic in Decimal."""
    subtotal = sum(
        (item.quantity * item.unit_price for item in items_data),
        Decimal("0.00"),
    )
    return subtotal, subtotal + additional_charges


def _serialize_expense(expense: Expense, db: Session) -> AdminExpenseOut:
    """Return an expense with administrator payment summaries."""
    total_paid = get_total_paid(db, expense.id)
    outstanding = get_outstanding(db, expense.id, expense.total_amount)
    payment_status = derive_payment_status(total_paid, expense.total_amount)

    data = AdminExpenseOut.model_validate(expense)
    data.total_paid = total_paid
    data.outstanding = outstanding
    data.payment_status = payment_status
    return data


@router.post("", status_code=status.HTTP_201_CREATED)
def create_expense(
    payload: ExpenseCreate,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    # Validate site
    site = db.get(Site, payload.site_id)
    if site is None or not site.is_active:
        raise HTTPException(status_code=400, detail="Invalid or inactive site")

    # Validate supplier
    supplier = db.get(Supplier, payload.supplier_id)
    if supplier is None or not supplier.is_active:
        raise HTTPException(status_code=400, detail="Invalid or inactive supplier")

    # Validate category
    category = db.get(ExpenseCategory, payload.category_id)
    if category is None or not category.is_active:
        raise HTTPException(status_code=400, detail="Invalid or inactive category")

    items_data = payload.items
    if not items_data:
        items_data = [ExpenseItemIn()]
    normalized_items = []
    for item in items_data:
        normalized_items.append(
            type(item)(
                item_name=item.item_name.strip() or "Other",
                unit=item.unit or "",
                quantity=item.quantity or Decimal("1"),
                unit_price=item.unit_price if item.unit_price is not None else Decimal("0"),
            )
        )

    subtotal, total_amount = _calc_totals(normalized_items, payload.additional_charges)

    expense = Expense(
        site_id=payload.site_id,
        supplier_id=payload.supplier_id,
        category_id=payload.category_id,
        created_by=current_user.id,
        expense_number=_generate_expense_number(),
        supplier_invoice_number=payload.supplier_invoice_number,
        invoice_date=payload.invoice_date,
        notes=payload.notes,
        additional_charges=payload.additional_charges,
        subtotal=subtotal,
        total_amount=total_amount,
        approval_status=ApprovalStatus.RECORDED,
        recipient_name=payload.recipient_name,
        recipient_address=payload.recipient_address,
        recipient_gstin=payload.recipient_gstin,
    )
    db.add(expense)
    db.flush()  # get expense.id before inserting items

    for item in normalized_items:
        line_total = item.quantity * item.unit_price
        db.add(ExpenseItem(
            expense_id=expense.id,
            item_name=item.item_name,
            unit=item.unit,
            quantity=item.quantity,
            unit_price=item.unit_price,
            line_total=line_total,
        ))

    audit_service.log(
        db,
        actor_user_id=current_user.id,
        action=audit_service.EXPENSE_CREATED,
        entity_type="expense",
        entity_id=expense.id,
        description=f"Expense {expense.expense_number} created",
        metadata={
            "expense_number": expense.expense_number,
            "site_id": expense.site_id,
            "admin_id": expense.created_by,
        },
    )
    db.commit()
    db.refresh(expense)
    return _serialize_expense(expense, db)


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(
    expense_id: int,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")

    from app.models import Payment

    db.query(Payment).filter(Payment.expense_id == expense_id).delete(
        synchronize_session=False
    )
    audit_service.log(
        db,
        actor_user_id=current_user.id,
        action=audit_service.EXPENSE_UPDATED,
        entity_type="expense",
        entity_id=expense.id,
        description=f"Expense {expense.expense_number} deleted",
        metadata={"expense_id": expense.id, "expense_number": expense.expense_number},
    )
    db.delete(expense)
    db.commit()


@router.get("", response_model=PaginatedResponse[AdminExpenseOut])
def list_expenses(
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
    page_params: Annotated[PageParams, Depends(get_page_params)],
    sort: Annotated[SortSpec, Depends(_get_sort_spec)],
    expense_number: str | None = Query(None, description="Filter by expense_number (case-insensitive substring)"),
    date_from: date | None = Query(None, description="Filter: created_at >= date (UTC)"),
    date_to: date | None = Query(None, description="Filter: created_at <= date (UTC)"),
    site_id: int | None = Query(None, description="Filter by site_id"),
    supplier_id: int | None = Query(None, description="Filter by supplier_id"),
    category_id: int | None = Query(None, description="Filter by category_id"),
    approval_status: str | None = Query(
        None, description="Filter by approval_status (DRAFT/SUBMITTED/RETURNED/APPROVED/REJECTED)"
    ),
):
    """Paginated administrator expense list with filters and sorting."""

    status_filter: ApprovalStatus | None = None
    if approval_status is not None:
        try:
            status_filter = ApprovalStatus(approval_status.upper())
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid approval_status '{approval_status}'",
            )

    stmt = select(Expense)
    conditions = []
    if expense_number is not None:
        conditions.append(Expense.expense_number.ilike(f"%{expense_number}%"))
    if date_from is not None:
        conditions.append(
            Expense.created_at >= datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        )
    if date_to is not None:
        conditions.append(
            Expense.created_at <= datetime.combine(date_to, time.max, tzinfo=timezone.utc)
        )
    if site_id is not None:
        conditions.append(Expense.site_id == site_id)
    if supplier_id is not None:
        conditions.append(Expense.supplier_id == supplier_id)
    if category_id is not None:
        conditions.append(Expense.category_id == category_id)
    if status_filter is not None:
        conditions.append(Expense.approval_status == status_filter)
    if conditions:
        stmt = stmt.where(and_(*conditions))

    result = paginate(
        stmt,
        page=page_params.page,
        page_size=page_params.page_size,
        sort=sort,
        allowlist=_ADMIN_EXPENSE_SORT,
        session=db,
    )

    return PaginatedResponse[AdminExpenseOut](
        items=[_serialize_expense(expense, db) for expense in result["items"]],
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        total_pages=result["total_pages"],
    )


@router.get("/{expense_id}")
def get_expense(
    expense_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")

    return _serialize_expense(expense, db)


@router.patch("/{expense_id}")
def update_expense(
    expense_id: int,
    payload: ExpenseUpdate,
    current_user: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")

    # An inactive (deactivated) site must not accept new expense activity
    site = db.get(Site, expense.site_id)
    if site is None or not site.is_active:
        raise HTTPException(status_code=400, detail="Invalid or inactive site")

    # DRAFT/RETURNED are retained for legacy records; RECORDED is the normal
    # directly-recorded expense and can be edited until its paid amount reaches/exceeds its total.
    if expense.approval_status not in (ApprovalStatus.DRAFT, ApprovalStatus.RETURNED, ApprovalStatus.RECORDED):
        raise HTTPException(
            status_code=400,
            detail="Only DRAFT, RETURNED, or RECORDED expenses can be edited",
        )

    if expense.approval_status == ApprovalStatus.RECORDED:
        from app.services.financial import get_total_paid
        if get_total_paid(db, expense.id) >= expense.total_amount:
            raise HTTPException(
                status_code=400,
                detail="A RECORDED expense cannot be edited after it is fully paid",
            )

    if payload.supplier_id is not None:
        supplier = db.get(Supplier, payload.supplier_id)
        if supplier is None or not supplier.is_active:
            raise HTTPException(status_code=400, detail="Invalid or inactive supplier")
        expense.supplier_id = payload.supplier_id

    if payload.category_id is not None:
        category = db.get(ExpenseCategory, payload.category_id)
        if category is None or not category.is_active:
            raise HTTPException(status_code=400, detail="Invalid or inactive category")
        expense.category_id = payload.category_id

    for field in (
        "supplier_invoice_number",
        "invoice_date",
        "notes",
        "recipient_name",
        "recipient_address",
        "recipient_gstin",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(expense, field, val)

    if payload.additional_charges is not None:
        expense.additional_charges = payload.additional_charges

    if payload.items is not None:
        # Replace all line items
        for item in expense.items:
            db.delete(item)
        db.flush()

        items_data = payload.items or [ExpenseItemIn()]
        for item in items_data:
            item_name = item.item_name.strip() or "Other"
            unit = item.unit or ""
            quantity = item.quantity or Decimal("1")
            unit_price = item.unit_price if item.unit_price is not None else Decimal("0")
            line_total = quantity * unit_price
            db.add(ExpenseItem(
                expense_id=expense.id,
                item_name=item_name,
                unit=unit,
                quantity=quantity,
                unit_price=unit_price,
                line_total=line_total,
            ))
        db.flush()
        db.refresh(expense)

    # Recalculate totals from current items
    current_items = db.query(ExpenseItem).filter(ExpenseItem.expense_id == expense.id).all()
    subtotal = sum((i.line_total for i in current_items), Decimal("0.00"))
    expense.subtotal = subtotal
    expense.total_amount = subtotal + expense.additional_charges

    if get_total_paid(db, expense.id) > expense.total_amount:
        raise HTTPException(
            status_code=400,
            detail="Expense total cannot be reduced below the recorded payment total",
        )

    audit_service.log(
        db,
        actor_user_id=current_user.id,
        action=audit_service.EXPENSE_UPDATED,
        entity_type="expense",
        entity_id=expense.id,
        description=f"Expense {expense.expense_number} updated",
        metadata={"expense_id": expense.id, "expense_number": expense.expense_number},
    )
    db.commit()
    db.refresh(expense)
    return _serialize_expense(expense, db)
