from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import AdminUser
from app.models import Budget, Site
from app.schemas.budgets import BudgetCreate, BudgetOut, BudgetUpdate
from app.services import audit_service

router = APIRouter(prefix="/api/v1/sites", tags=["Budgets"])


@router.post("/{site_id}/budget", response_model=BudgetOut, status_code=status.HTTP_201_CREATED)
def create_budget(
    site_id: int,
    payload: BudgetCreate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")

    existing = db.query(Budget).filter(Budget.site_id == site_id).first()
    if existing:
        raise HTTPException(status_code=409, detail="Budget already exists for this site")

    budget = Budget(site_id=site_id, **payload.model_dump())
    db.add(budget)
    site.budget = budget.approved_amount
    db.flush()  # get budget.id before audit
    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.BUDGET_CREATED,
        entity_type="budget",
        entity_id=budget.id,
        description=f"Budget created for site {site_id}",
        metadata={"site_id": site_id, "amount": str(budget.approved_amount)},
    )
    db.commit()
    db.refresh(budget)
    return budget


@router.get("/{site_id}/budget", response_model=BudgetOut)
def get_budget(
    site_id: int,
    _admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    _ = _admin
    site = db.get(Site, site_id)
    if site is None:
        raise HTTPException(status_code=404, detail="Site not found")

    budget = db.query(Budget).filter(Budget.site_id == site_id).first()
    if budget is None:
        raise HTTPException(status_code=404, detail="No budget set for this site")
    return budget


@router.patch("/{site_id}/budget", response_model=BudgetOut)
def update_budget(
    site_id: int,
    payload: BudgetUpdate,
    admin: AdminUser,
    db: Annotated[Session, Depends(get_db)],
):
    budget = db.query(Budget).filter(Budget.site_id == site_id).first()
    if budget is None:
        raise HTTPException(status_code=404, detail="No budget set for this site")

    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(budget, field, value)
    if payload.approved_amount is not None:
        budget_record = db.get(Site, site_id)
        if budget_record is not None:
            budget_record.budget = budget.approved_amount

    audit_service.log(
        db,
        actor_user_id=admin.id,
        action=audit_service.BUDGET_UPDATED,
        entity_type="budget",
        entity_id=budget.id,
        description=f"Budget updated for site {site_id}",
        metadata={"site_id": site_id, "amount": str(budget.approved_amount)},
    )
    db.commit()
    db.refresh(budget)
    return budget
