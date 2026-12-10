from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AdminUser, CurrentUser
from app.models import ExpenseCategory, Supplier, SiteType
from app.schemas.suppliers import (
    CategoryCreate,
    CategoryOut,
    SupplierCreate,
    SupplierOut,
    SupplierUpdate,
)
from app.services import audit_service

router = APIRouter(prefix="/api/v1", tags=["Suppliers & Categories"])


@router.post("/suppliers", response_model=SupplierOut, status_code=status.HTTP_201_CREATED)
def create_supplier(
    payload: SupplierCreate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    # Check for duplicate supplier name
    existing = db.query(Supplier).filter(Supplier.name == payload.name).first()
    if existing:
        raise HTTPException(status_code=409, detail="Supplier name already exists")

    supplier = Supplier(**payload.model_dump())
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


@router.get("/suppliers", response_model=list[SupplierOut])
def list_suppliers(
    _current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    _ = _current_user
    return db.query(Supplier).order_by(Supplier.id).all()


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
        db.commit()
        db.refresh(category)
        return category
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="A category with this name already exists for the given site type",
        )


@router.get("/expense-categories", response_model=list[CategoryOut])
def list_categories(
    _current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    _ = _current_user
    return db.query(ExpenseCategory).order_by(ExpenseCategory.id).all()
