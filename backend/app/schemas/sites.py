from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, field_validator


class SiteTypeOut(BaseModel):
    id: int
    name: str
    is_active: bool
    model_config = {"from_attributes": True}


class SiteCreate(BaseModel):
    name: str
    site_code: str
    address: str | None = None
    site_type_id: int

    @field_validator("name", "site_code")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be blank")
        return v.strip()


class SiteUpdate(BaseModel):
    name: str | None = None
    address: str | None = None
    site_type_id: int | None = None


class SiteOut(BaseModel):
    id: int
    name: str
    site_code: str
    address: str | None
    site_type_id: int
    budget: Decimal
    is_active: bool
    created_at: datetime
    model_config = {"from_attributes": True}
