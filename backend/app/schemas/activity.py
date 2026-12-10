"""Pydantic schemas for the activity (audit trail) endpoints."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class ActivityOut(BaseModel):
    """
    One audit-trail entry as exposed by `GET /api/v1/activity`.

    `metadata` serializes the ORM column `metadata_json` (already
    sanitized to IDs/names/statuses at write time — never secrets).
    """

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    actor_user_id: int
    action: str
    entity_type: str
    entity_id: int
    description: str
    metadata: dict[str, Any] | None = Field(
        default=None,
        validation_alias="metadata_json",
    )
    created_at: datetime
