from datetime import datetime

from pydantic import BaseModel, EmailStr, field_validator

from app.models.user import UserRole


class UserCreate(BaseModel):
    full_name: str
    email: EmailStr
    password: str
    role: UserRole = UserRole.ADMIN

    @field_validator("full_name")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("must not be blank")
        return v.strip()

    @field_validator("email", mode="before")
    @classmethod
    def normalise_email(cls, v: str) -> str:
        return v.strip().lower()

    @field_validator("role")
    @classmethod
    def administrator_only(cls, value: UserRole) -> UserRole:
        if value is not UserRole.ADMIN:
            raise ValueError("Only administrator accounts can be created")
        return value


class UserOut(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    model_config = {"from_attributes": True}


class AssignmentCreate(BaseModel):
    operator_id: int


class AssignmentOut(BaseModel):
    id: int
    site_id: int
    operator_id: int
    assigned_by: int
    assigned_at: datetime
    ended_at: datetime | None
    is_active: bool
    site_name: str | None = None
    operator_name: str | None = None
    model_config = {"from_attributes": True}


class UserDetailOut(UserOut):
    """Admin-only user detail: profile + assignment history."""
    current_assignments: list[AssignmentOut] = []
    assignment_history: list[AssignmentOut] = []
