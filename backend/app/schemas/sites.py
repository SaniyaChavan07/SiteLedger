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


class SupplierSummaryItem(BaseModel):
    supplier_id: int
    supplier_name: str
    expense_count: int
    total_amount: Decimal
    paid_total: Decimal
    outstanding_total: Decimal


class ApprovalHistoryCounts(BaseModel):
    total_expense_count: int
    approved_count: int
    approved_total: Decimal
    pending_count: int
    rejected_count: int
    returned_count: int
    draft_count: int


class TimelineEventOut(BaseModel):
    """A single event in a site's activity timeline (task 3.1 contract)."""
    event_type: str
    description: str
    actor_name: str | None = None
    entity_type: str | None = None
    entity_id: int | None = None
    occurred_at: datetime


class SiteSummaryOut(BaseModel):
    site_id: int
    site_name: str
    site_code: str
    total_expense_count: int
    total_expense_amount: Decimal
    approved_count: int
    approved_total: Decimal
    pending_count: int
    rejected_count: int
    returned_count: int
    draft_count: int
    supplier_summary: list[SupplierSummaryItem]
    approval_history_counts: ApprovalHistoryCounts


class TimelineEventOut(BaseModel):
    """
    One entry of a site's unified activity timeline.

    Sources:
    - 'audit_log'  → row from the append-only AuditLog table.
    - 'derived'    → synthesized from SiteAssignment / ExpenseApprovalEvent
                     rows (assignment starts/ends, approval decisions).
    """
    event_time: datetime
    event_type: str
    actor_description: str
    entity_type: str
    entity_id: int
    description: str
    source: str
