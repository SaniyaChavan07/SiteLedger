import uuid
from decimal import Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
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
from app.services.financial import derive_payment_status, get_outstanding, get_total_paid
from app.services import audit_service

router = APIRouter(prefix="/api/v1/expenses", tags=["Expenses"])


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


@router.get("")
def list_expenses(
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    is_admin = current_user.role == UserRole.ADMIN
    if is_admin:
        expenses = db.query(Expense).order_by(Expense.id).all()
    else:
        expenses = (
            db.query(Expense)
            .filter(Expense.created_by == current_user.id)
            .order_by(Expense.id)
            .all()
        )
    return [_serialize_expense(e, db, is_admin) for e in expenses]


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
