"""
Reusable pagination and sorting helpers.

Contract (design: Pagination & sorting utility):
- PageParams / get_page_params provide a FastAPI dependency producing
  `page` (>= 1) and an effective `page_size` clamped to [1, 100].
  The UI offers 10/25/50, but any value in range is accepted server-side.
- SortSpec resolves a sort alias against a caller-supplied allowlist
  mapping alias -> InstrumentedAttribute. Unknown aliases raise 400
  "not sortable". Columns are never built from raw strings.
- paginate() applies: (caller-applied filters) -> count -> deterministic
  order_by (allowlisted column, then primary key ascending) -> offset/limit,
  and returns {items, total, page, page_size, total_pages}.
"""

import math
from typing import Any

from fastapi import HTTPException, Query, status
from pydantic import BaseModel, field_validator
from sqlalchemy import Column, asc, desc, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session
from sqlalchemy.sql import Select

# User-selectable page sizes offered by the frontend; backend accepts
# any integer clamped to [MIN_PAGE_SIZE, MAX_PAGE_SIZE].
PAGE_SIZE_CHOICES = (10, 25, 50)
MIN_PAGE_SIZE = 1
MAX_PAGE_SIZE = 100
DEFAULT_PAGE_SIZE = 10


class PageParams(BaseModel):
    page: int
    page_size: int


def get_page_params(
    page: int = Query(1, description="Page number (1-based)"),
    page_size: int = Query(DEFAULT_PAGE_SIZE, description="Items per page (10/25/50)"),
) -> PageParams:
    """FastAPI dependency: parse and clamp pagination query parameters."""
    page = max(1, page)
    page_size = max(MIN_PAGE_SIZE, min(page_size, MAX_PAGE_SIZE))
    return PageParams(page=page, page_size=page_size)


class SortSpec(BaseModel):
    sort: str | None = None
    order: str = "asc"

    @field_validator("order")
    @classmethod
    def validate_order(cls, v: str) -> str:
        v = v.lower()
        if v not in ("asc", "desc"):
            raise ValueError("order must be 'asc' or 'desc'")
        return v

    def resolve(self, allowlist: dict[str, InstrumentedAttribute]) -> InstrumentedAttribute | None:
        """
        Resolve `sort` against the allowlist. Returns the mapped column, or
        None when no sort was requested. Unknown alias -> 400 "not sortable".
        """
        if self.sort is None:
            return None
        if self.sort not in allowlist:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Field '{self.sort}' is not sortable",
            )
        return allowlist[self.sort]

    def apply(self, column: InstrumentedAttribute) -> Any:
        return asc(column) if self.order == "asc" else desc(column)


def _primary_key_column(entity: type) -> Column | None:
    """Best-effort single-column primary key of a mapped entity."""
    mapper = getattr(entity, "__mapper__", None)
    if mapper is None:
        return None
    pk = mapper.primary_key
    if len(pk) == 1:
        return pk[0]
    return None


def paginate(
    query: Select,
    page: int,
    page_size: int,
    sort: SortSpec | None,
    allowlist: dict[str, InstrumentedAttribute],
    session: Session,
) -> dict:
    """
    Execute a paginated query against `session`.

    `query` must already carry all filters/joins (caller-applied). This helper
    counts the filtered set, applies a deterministic order (allowlisted sort
    column if requested, then the entity's primary key ascending) and slices
    via offset/limit.

    Returns {items, total, page, page_size, total_pages}.
    """
    if page < 1:
        page = 1
    page_size = max(MIN_PAGE_SIZE, min(page_size, MAX_PAGE_SIZE))

    # Total AFTER filters, BEFORE offset/limit
    count_stmt = select(func.count()).select_from(query.subquery())
    total = session.scalar(count_stmt) or 0

    # Deterministic ordering: allowlisted column first, then PK ascending
    stmt = query
    pk_column: Column | None = None
    entities = {d["entity"] for d in query.column_descriptions if d.get("entity") is not None}
    for entity in entities:
        pk_column = _primary_key_column(entity)
        if pk_column is not None:
            break

    if sort is not None and sort.sort is not None:
        sort_column = sort.resolve(allowlist)
        stmt = stmt.order_by(sort.apply(sort_column))
    if pk_column is not None:
        stmt = stmt.order_by(asc(pk_column))

    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    items = list(session.scalars(stmt).unique().all())

    total_pages = math.ceil(total / page_size) if total > 0 else 0

    return {
        "items": items,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
    }


# Convenience re-export so routers can accept ORM Query too, if needed later.
__all__ = [
    "PageParams",
    "get_page_params",
    "SortSpec",
    "paginate",
    "PAGE_SIZE_CHOICES",
    "MIN_PAGE_SIZE",
    "MAX_PAGE_SIZE",
    "DEFAULT_PAGE_SIZE",
]
