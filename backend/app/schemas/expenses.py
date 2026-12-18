from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, field_validator


# ── Shared item schemas ───────────────────────────────────────────────────────

class ExpenseItemIn(BaseModel):
    item_name: str
    unit: str
    quantity: Decimal
    unit_price: Decimal
    material_id: int | None = None

    @field_validator("item_name", "unit")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be blank")
        return v.strip()

    @field_validator("quantity")
    @classmethod
    def positive_qty(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("quantity must be positive")
        return v

    @field_validator("unit_price")
    @classmethod
    def non_negative_price(cls, v: Decimal) -> Decimal:
        if v < 0:
            raise ValueError("unit_price must be non-negative")
        return v


class ExpenseItemOut(BaseModel):
    id: int
    item_name: str
    unit: str
    quantity: Decimal
    unit_price: Decimal
    line_total: Decimal
    material_id: int | None
    model_config = {"from_attributes": True}


# ── Expense create / update ───────────────────────────────────────────────────

class ExpenseCreate(BaseModel):
    site_id: int
    supplier_id: int
    category_id: int
    contract_id: int | None = None
    supplier_invoice_number: str | None = None
    invoice_date: date | None = None
    notes: str | None = None
    recipient_name: str | None = None
    recipient_address: str | None = None
    recipient_gstin: str | None = None
    additional_charges: Decimal = Decimal("0.00")
    items: list[ExpenseItemIn]

    @field_validator("additional_charges")
    @classmethod
    def non_negative(cls, v: Decimal) -> Decimal:
        if v < 0:
            raise ValueError("additional_charges must be non-negative")
        return v

    @field_validator("items")
    @classmethod
    def at_least_one(cls, v: list) -> list:
        if not v:
            raise ValueError("at least one line item is required")
        return v


class ExpenseUpdate(BaseModel):
    supplier_id: int | None = None
    category_id: int | None = None
    contract_id: int | None = None
    supplier_invoice_number: str | None = None
    invoice_date: date | None = None
    notes: str | None = None
    recipient_name: str | None = None
    recipient_address: str | None = None
    recipient_gstin: str | None = None
    additional_charges: Decimal | None = None
    items: list[ExpenseItemIn] | None = None

    @field_validator("additional_charges")
    @classmethod
    def non_negative(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and v < 0:
            raise ValueError("additional_charges must be non-negative")
        return v


# ── Attachment ────────────────────────────────────────────────────────────────

class AttachmentOut(BaseModel):
    id: int
    expense_id: int
    original_filename: str
    mime_type: str | None
    file_size_bytes: int | None
    uploaded_at: datetime
    model_config = {"from_attributes": True}


# ── Role-split expense response schemas ───────────────────────────────────────

class _ExpenseBase(BaseModel):
    """Fields safe for both Admin and Operator."""
    id: int
    expense_number: str
    site_id: int
    supplier_id: int
    category_id: int
    contract_id: int | None
    created_by: int
    supplier_invoice_number: str | None
    invoice_date: date | None
    notes: str | None
    additional_charges: Decimal
    subtotal: Decimal
    total_amount: Decimal
    approval_status: str
    created_at: datetime
    updated_at: datetime
    submitted_at: datetime | None
    items: list[ExpenseItemOut] = []
    attachments: list[AttachmentOut] = []
    model_config = {"from_attributes": True}


class OperatorExpenseOut(_ExpenseBase):
    """
    Expense response for SITE_OPERATOR.
    Payment fields are intentionally absent — operators must never
    receive payment amounts, references or history.
    """
    pass


class AdminExpenseOut(_ExpenseBase):
    """
    Expense response for ADMIN.
    Includes derived payment summary fields.
    """
    total_paid: Decimal = Decimal("0.00")
    outstanding: Decimal = Decimal("0.00")
    payment_status: str = "NOT_PAID"
    supplier_name: str | None = None
    category_name: str | None = None


# Backwards-compatible alias used by existing expense router
ExpenseOut = OperatorExpenseOut


# ── Approval schemas ──────────────────────────────────────────────────────────

class ApprovalEventOut(BaseModel):
    id: int
    expense_id: int
    admin_id: int
    decision: str
    reason: str | None
    payment_mode: str | None
    payment_amount: Decimal | None
    created_at: datetime
    model_config = {"from_attributes": True}


class ApproveRequest(BaseModel):
    """
    Optional initial payment during approval.
    When initial_payment is supplied it must have a positive amount
    and a payment_method. A Payment DB record is created in the same
    transaction as the approval event.
    """
    initial_payment: "InitialPaymentIn | None" = None


class InitialPaymentIn(BaseModel):
    amount: Decimal
    payment_method: str          # maps to PaymentMode enum value
    payment_date: date | None = None
    reference_number: str | None = None
    notes: str | None = None

    @field_validator("amount")
    @classmethod
    def positive_amount(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("amount must be positive")
        return v

    @field_validator("payment_method")
    @classmethod
    def valid_method(cls, v: str) -> str:
        allowed = {"CASH", "BANK_TRANSFER", "CHEQUE", "UPI", "OTHER"}
        if v.upper() not in allowed:
            raise ValueError(f"payment_method must be one of {allowed}")
        return v.upper()


class ReturnRequest(BaseModel):
    reason: str

    @field_validator("reason")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("reason must not be blank")
        return v.strip()


class RejectRequest(BaseModel):
    reason: str

    @field_validator("reason")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("reason must not be blank")
        return v.strip()


# ── Payment schemas ───────────────────────────────────────────────────────────

class PaymentCreate(BaseModel):
    amount: Decimal
    payment_method: str
    payment_date: date | None = None
    reference_number: str | None = None
    notes: str | None = None

    @field_validator("amount")
    @classmethod
    def positive_amount(cls, v: Decimal) -> Decimal:
        if v <= 0:
            raise ValueError("amount must be positive")
        return v

    @field_validator("payment_method")
    @classmethod
    def valid_method(cls, v: str) -> str:
        allowed = {"CASH", "BANK_TRANSFER", "CHEQUE", "UPI", "OTHER"}
        if v.upper() not in allowed:
            raise ValueError(f"payment_method must be one of {allowed}")
        return v.upper()


class PaymentOut(BaseModel):
    id: int
    expense_id: int
    recorded_by: int
    amount: Decimal
    payment_date: date
    payment_mode: str
    reference_number: str | None
    remarks: str | None
    created_at: datetime
    model_config = {"from_attributes": True}


# ── Dashboard schemas ─────────────────────────────────────────────────────────

class AdminDashboardOut(BaseModel):
    total_sites: int
    active_sites: int
    inactive_sites: int = 0
    total_expenses: Decimal
    total_paid: Decimal
    total_outstanding: Decimal
    pending_approval: int = 0
    approved_total: Decimal = Decimal("0.00")
    rejected_count: int = 0


class OperatorDashboardOut(BaseModel):
    # Site counts — always global for this operator (unfiltered).
    assigned_sites: int          # currently-active assignments
    # Expense counts — respect optional date_from / date_to / site_id filters.
    total_expenses: int          # all statuses combined
    draft_expenses: int
    submitted_expenses: int
    returned_expenses: int
    approved_expenses: int
    # NOTE: NO payment / financial / amount fields — ever.
