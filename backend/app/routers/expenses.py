import uuid
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import CurrentUser
from app.models import (
    Contract,
    Expense,
    ExpenseCategory,
    ExpenseItem,
    Site,
    SiteAssignment,
    Supplier,
    UserRole,
    ApprovalStatus,
)
from app.schemas.expenses import (
    AdminExpenseOut,
    ExpenseCreate,
    ExpenseUpdate,
    OperatorExpenseOut,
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

_OPERATOR_EXPENSE_SORT = {
    "created_at": Expense.created_at,
    "approval_status": Expense.approval_status,
    "id": Expense.id,
}
_ADMIN_EXPENSE_SORT = {**_OPERATOR_EXPENSE_SORT, "total_amount": Expense.total_amount}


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


def _verify_operator_site_access(db: Session, operator_id: int, site_id: int) -> None:
    assignment = (
        db.query(SiteAssignment)
        .filter(
            SiteAssignment.site_id == site_id,
            SiteAssignment.operator_id == operator_id,
            SiteAssignment.is_active.is_(True),
        )
        .first()
    )
    if assignment is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not assigned to this site",
        )


def _serialize_expense(expense: Expense, db: Session, is_admin: bool):
    """Return the correct schema instance depending on caller role."""
    if not is_admin:
        return OperatorExpenseOut.model_validate(expense)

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
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    # Validate site
    site = db.get(Site, payload.site_id)
    if site is None or not site.is_active:
        raise HTTPException(status_code=400, detail="Invalid or inactive site")

    # Operators must be assigned to the site
    if current_user.role == UserRole.SITE_OPERATOR:
        _verify_operator_site_access(db, current_user.id, payload.site_id)

    # Validate supplier
    supplier = db.get(Supplier, payload.supplier_id)
    if supplier is None or not supplier.is_active:
        raise HTTPException(status_code=400, detail="Invalid or inactive supplier")

    # Validate category
    category = db.get(ExpenseCategory, payload.category_id)
    if category is None or not category.is_active:
        raise HTTPException(status_code=400, detail="Invalid or inactive category")

    # Validate optional contract
    if payload.contract_id is not None:
        contract = db.get(Contract, payload.contract_id)
        if contract is None or contract.site_id != payload.site_id:
            raise HTTPException(status_code=400, detail="Invalid contract for this site")

    subtotal, total_amount = _calc_totals(payload.items, payload.additional_charges)

    expense = Expense(
        site_id=payload.site_id,
        supplier_id=payload.supplier_id,
        category_id=payload.category_id,
        contract_id=payload.contract_id,
        created_by=current_user.id,
        expense_number=_generate_expense_number(),
        supplier_invoice_number=payload.supplier_invoice_number,
        invoice_date=payload.invoice_date,
        notes=payload.notes,
        additional_charges=payload.additional_charges,
        subtotal=subtotal,
        total_amount=total_amount,
        approval_status=ApprovalStatus.DRAFT,
    )
    db.add(expense)
    db.flush()  # get expense.id before inserting items

    for item in payload.items:
        line_total = item.quantity * item.unit_price
        db.add(ExpenseItem(
            expense_id=expense.id,
            material_id=item.material_id,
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
            "operator_id": expense.created_by,
        },
    )
    db.commit()
    db.refresh(expense)
    return _serialize_expense(expense, db, current_user.role == UserRole.ADMIN)


@router.get("", response_model=None)
def list_expenses(
    current_user: CurrentUser,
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
    """
    Paginated expense list.
    Admin sees all expenses; operator sees only their own.
    Filters: expense_number (ilike), date_from/date_to on created_at,
             site_id, supplier_id, category_id, approval_status.
    Sort allowlist: created_at, approval_status, id (+ total_amount for admin only).
    """
    is_admin = current_user.role == UserRole.ADMIN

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
    if not is_admin:
        stmt = stmt.where(Expense.created_by == current_user.id)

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

    allowlist = _ADMIN_EXPENSE_SORT if is_admin else _OPERATOR_EXPENSE_SORT
    result = paginate(
        stmt,
        page=page_params.page,
        page_size=page_params.page_size,
        sort=sort,
        allowlist=allowlist,
        session=db,
    )

    items = [_serialize_expense(e, db, is_admin) for e in result["items"]]
    if is_admin:
        return PaginatedResponse[AdminExpenseOut](
            items=items,
            total=result["total"],
            page=result["page"],
            page_size=result["page_size"],
            total_pages=result["total_pages"],
        )
    return PaginatedResponse[OperatorExpenseOut](
        items=items,
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        total_pages=result["total_pages"],
    )


@router.get("/{expense_id}")
def get_expense(
    expense_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")

    if current_user.role != UserRole.ADMIN:
        if expense.created_by != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")

    return _serialize_expense(expense, db, current_user.role == UserRole.ADMIN)


@router.patch("/{expense_id}")
def update_expense(
    expense_id: int,
    payload: ExpenseUpdate,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")

    # An inactive (deactivated) site must not accept new expense activity
    site = db.get(Site, expense.site_id)
    if site is None or not site.is_active:
        raise HTTPException(status_code=400, detail="Invalid or inactive site")

    # Only the creator can edit
    if expense.created_by != current_user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    # Only DRAFT or RETURNED expenses can be edited
    if expense.approval_status not in (ApprovalStatus.DRAFT, ApprovalStatus.RETURNED):
        raise HTTPException(
            status_code=400,
            detail="Only DRAFT or RETURNED expenses can be edited",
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

    if payload.contract_id is not None:
        contract = db.get(Contract, payload.contract_id)
        if contract is None or contract.site_id != expense.site_id:
            raise HTTPException(status_code=400, detail="Invalid contract for this site")
        expense.contract_id = payload.contract_id

    for field in ("supplier_invoice_number", "invoice_date", "notes"):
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

        for item in payload.items:
            line_total = item.quantity * item.unit_price
            db.add(ExpenseItem(
                expense_id=expense.id,
                material_id=item.material_id,
                item_name=item.item_name,
                unit=item.unit,
                quantity=item.quantity,
                unit_price=item.unit_price,
                line_total=line_total,
            ))
        db.flush()
        db.refresh(expense)

    # Recalculate totals from current items
    current_items = db.query(ExpenseItem).filter(ExpenseItem.expense_id == expense.id).all()
    subtotal = sum((i.line_total for i in current_items), Decimal("0.00"))
    expense.subtotal = subtotal
    expense.total_amount = subtotal + expense.additional_charges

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
    return _serialize_expense(expense, db, current_user.role == UserRole.ADMIN)
