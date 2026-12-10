"""Pydantic schemas for the notifications endpoints."""

from datetime import datetime

from pydantic import BaseModel, computed_field


class NotificationOut(BaseModel):
    model_config = {"from_attributes": True}

    id: int
    recipient_user_id: int
    event_type: str
    title: str
    message: str
    entity_type: str | None
    entity_id: int | None
    created_at: datetime
    read_at: datetime | None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_read(self) -> bool:
        return self.read_at is not None


class UnreadCountOut(BaseModel):
    count: int


class MarkAllReadOut(BaseModel):
    updated_count: int
