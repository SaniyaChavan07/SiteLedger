from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AdminUser, CurrentUser
from app.models import ExpenseCategory, Supplier, SiteType
from app.schemas.pagination import PaginatedResponse
from app.schemas.suppliers import (
    CategoryCreate,
    CategoryOut,
    SupplierCreate,
    SupplierOut,
    SupplierUpdate,
)
from app.services import audit_service
from app.services.pagination import (
    PageParams,
    SortSpec,
    get_page_params,
    paginate,
)

router = APIRouter(prefix="/api/v1", tags=["Suppliers & Categories"])

SUPPLIER_SORT_ALLOWLIST: dict = {
    "name": Supplier.name,
    "created_at": Supplier.created_at,
    "id": Supplier.id,
}

CATEGORY_SORT_ALLOWLIST: dict = {
    "name": ExpenseCategory.name,
    "created_at": ExpenseCategory.created_at,
    "id": ExpenseCategory.id,
}


def _get_sort_spec(
    sort: str | None = Query(None, description="Sort field alias"),
    order: str = Query("asc", pattern="^(asc|desc)$", description="Sort direction"),
) -> SortSpec:
    return SortSpec(sort=sort, order=order)


@router.post("/suppliers", response_model=SupplierOut, status_code=status.HTTP_201_CREATED)
def create_supplier(
    payload: SupplierCreate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    # Case-insensitive duplicate check
    normalized_name = " ".join(payload.name.split()).casefold()
    existing = next(
        (
            supplier for supplier in db.query(Supplier).all()
            if " ".join(supplier.name.split()).casefold() == normalized_name
        ),
        None,
    )
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"A supplier named '{existing.name}' already exists",
        )

    data = payload.model_dump()
    data["name"] = " ".join(payload.name.split())
    supplier = Supplier(**data)
    db.add(supplier)
    db.flush()  # get supplier.id before audit
    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.SUPPLIER_CREATED,
        entity_type="supplier",
        entity_id=supplier.id,
        description=f"Supplier '{supplier.name}' created",
        metadata={"id": supplier.id, "name": supplier.name},
    )
    db.commit()
    db.refresh(supplier)
    return supplier


@router.get("/suppliers", response_model=PaginatedResponse[SupplierOut])
def list_suppliers(
    _current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page_params: Annotated[PageParams, Depends(get_page_params)],
    sort: Annotated[SortSpec, Depends(_get_sort_spec)],
    search: str | None = Query(None, description="Filter by name (case-insensitive substring)"),
    is_active: bool | None = Query(None, description="Filter by is_active"),
):
    """
    Paginated supplier list. Any authenticated user can read; only Admin can create/update.
    Filters: search (name ilike), is_active.
    Sort allowlist: name, created_at, id.
    """
    _ = _current_user
    stmt = select(Supplier)

    conditions = []
    if search is not None:
        conditions.append(Supplier.name.ilike(f"%{search}%"))
    if is_active is not None:
        conditions.append(Supplier.is_active.is_(is_active))
    if conditions:
        stmt = stmt.where(and_(*conditions))

    return paginate(
        stmt,
        page=page_params.page,
        page_size=page_params.page_size,
        sort=sort,
        allowlist=SUPPLIER_SORT_ALLOWLIST,
        session=db,
    )


@router.delete("/suppliers/{supplier_id}", status_code=204)
def delete_supplier(
    supplier_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    _ = _admin
    supplier = db.get(Supplier, supplier_id)
    if supplier is None:
        raise HTTPException(status_code=404, detail="Supplier not found")

    from app.models import Expense as _Expense
    expense_count = db.query(func.count(_Expense.id)).filter(_Expense.supplier_id == supplier_id).scalar() or 0
    if expense_count > 0:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot delete: this supplier is referenced by {expense_count} expense(s). Deactivate instead.",
        )

    db.delete(supplier)
    db.commit()


@router.patch("/suppliers/{supplier_id}", response_model=SupplierOut)
def update_supplier(
    supplier_id: int,
    payload: SupplierUpdate,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    _ = _admin
    supplier = db.get(Supplier, supplier_id)
    if supplier is None:
        raise HTTPException(status_code=404, detail="Supplier not found")

    changed_fields = list(payload.model_dump(exclude_unset=True).keys())
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(supplier, field, value)

    audit_service.log(
        db,
        actor_user_id=_admin.id,
        action=audit_service.SUPPLIER_UPDATED,
        entity_type="supplier",
        entity_id=supplier.id,
        description=f"Supplier '{supplier.name}' updated (fields: {', '.join(changed_fields) or 'none'})",
        metadata={"id": supplier.id, "name": supplier.name},
    )
    db.commit()
    db.refresh(supplier)
    return supplier


@router.delete("/expense-categories/{category_id}", status_code=204)
def delete_category(
    category_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    _ = _admin
    category = db.get(ExpenseCategory, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")

    from app.models import Expense as _Expense
    expense_count = db.query(func.count(_Expense.id)).filter(_Expense.category_id == category_id).scalar() or 0
    if expense_count > 0:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot delete: this category is used by {expense_count} expense(s). Deactivate instead.",
        )

    db.delete(category)
    db.commit()


@router.patch("/expense-categories/{category_id}", response_model=CategoryOut)
def update_category(
    category_id: int,
    payload: CategoryCreate,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    _ = _admin
    category = db.get(ExpenseCategory, category_id)
    if category is None:
        raise HTTPException(status_code=404, detail="Category not found")

    if payload.site_type_id is not None:
        site_type = db.get(SiteType, payload.site_type_id)
        if site_type is None or not site_type.is_active:
            raise HTTPException(status_code=400, detail=f"Invalid or inactive site type id: {payload.site_type_id}")

    try:
        category.name = payload.name.strip()
        if payload.description is not None:
            category.description = payload.description.strip() or None
        category.site_type_id = payload.site_type_id
        db.commit()
        db.refresh(category)
        return category
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="A category with this name already exists for the given site type")


@router.post(
    "/expense-categories",
    response_model=CategoryOut,
    status_code=status.HTTP_201_CREATED,
)
def create_category(
    payload: CategoryCreate,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    _ = _admin
    # Validate site_type_id if provided
    if payload.site_type_id is not None:
        site_type = db.get(SiteType, payload.site_type_id)
        if site_type is None or not site_type.is_active:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid or inactive site type id: {payload.site_type_id}",
            )

    try:
        category = ExpenseCategory(**payload.model_dump())
        db.add(category)
        db.flush()  # get category.id before audit
        audit_service.log(
            db,
            actor_user_id=_admin.id,
            action=audit_service.CATEGORY_CREATED,
            entity_type="expense_category",
            entity_id=category.id,
            description=f"Expense category '{category.name}' created",
            metadata={"id": category.id, "name": category.name},
        )
        db.commit()
        db.refresh(category)
        return category
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A category with this name already exists for the given site type",
        )


@router.get("/expense-categories", response_model=PaginatedResponse[CategoryOut])
def list_categories(
    _current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    page_params: Annotated[PageParams, Depends(get_page_params)],
    sort: Annotated[SortSpec, Depends(_get_sort_spec)],
    search: str | None = Query(None, description="Filter by name (case-insensitive substring)"),
    is_active: bool | None = Query(None, description="Filter by is_active"),
):
    """
    Paginated expense category list. Any authenticated user can read.
    Filters: search (name ilike), is_active.
    Sort allowlist: name, created_at, id.
    """
    _ = _current_user
    stmt = select(ExpenseCategory)

    conditions = []
    if search is not None:
        conditions.append(ExpenseCategory.name.ilike(f"%{search}%"))
    if is_active is not None:
        conditions.append(ExpenseCategory.is_active.is_(is_active))
    if conditions:
        stmt = stmt.where(and_(*conditions))

    return paginate(
        stmt,
        page=page_params.page,
        page_size=page_params.page_size,
        sort=sort,
        allowlist=CATEGORY_SORT_ALLOWLIST,
        session=db,
    )
