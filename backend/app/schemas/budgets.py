from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, field_validator


class BudgetCreate(BaseModel):
    approved_amount: Decimal
    notes: str | None = None

    @field_validator("approved_amount")
    @classmethod
    def non_negative(cls, v: Decimal) -> Decimal:
        if v < Decimal("0"):
            raise ValueError("approved_amount must be non-negative")
        return v


class BudgetUpdate(BaseModel):
    approved_amount: Decimal | None = None
    notes: str | None = None

    @field_validator("approved_amount")
    @classmethod
    def non_negative(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and v < Decimal("0"):
            raise ValueError("approved_amount must be non-negative")
        return v


class BudgetOut(BaseModel):
    id: int
    site_id: int
    approved_amount: Decimal
    notes: str | None
    created_at: datetime
    updated_at: datetime
    model_config = {"from_attributes": True}
