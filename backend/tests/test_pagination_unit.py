"""
Focused unit tests for the pagination/sorting utility (task 1.3).

Uses a throwaway in-memory SQLite model so no PostgreSQL test harness is
required — the DB-backed property tests (partition, bounds) live in
tests/test_properties.py (task 1.4).
"""

import pytest
from fastapi import HTTPException
from sqlalchemy import Integer, String, create_engine, insert, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from app.services.pagination import (
    MAX_PAGE_SIZE,
    SortSpec,
    get_page_params,
    paginate,
)


class Base(DeclarativeBase):
    pass


class Widget(Base):
    __tablename__ = "widgets"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)


@pytest.fixture()
def session():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        s.execute(
            insert(Widget),
            [{"id": i, "name": f"widget-{(i * 7) % 25:02d}"} for i in range(1, 42)],
        )
        s.commit()
        yield s


ALLOWLIST = {"name": Widget.name}


def base_query() -> select:
    return select(Widget)


# ── PageParams dependency ────────────────────────────────────────────────────

def test_get_page_params_defaults():
    p = get_page_params(1, 10)
    assert p.page == 1 and p.page_size == 10


def test_get_page_params_clamps_to_100():
    p = get_page_params(1, 500)
    assert p.page_size == MAX_PAGE_SIZE


def test_paginate_effective_page_size_clamped(session):
    result = paginate(base_query(), 1, 500, None, ALLOWLIST, session)
    assert result["page_size"] == MAX_PAGE_SIZE
    assert result["total"] == 41
    assert len(result["items"]) == 41  # clamp larger than dataset


def test_paginate_rejects_page_below_one_via_clamp(session):
    result = paginate(base_query(), -5, 10, None, ALLOWLIST, session)
    assert result["page"] == 1


# ── Basic pagination ──────────────────────────────────────────────────────────

def test_paginate_first_page(session):
    r = paginate(base_query(), 1, 10, None, ALLOWLIST, session)
    assert [w.id for w in r["items"]] == list(range(1, 11))
    assert r["total"] == 41 and r["total_pages"] == 5


def test_paginate_last_partial_page(session):
    r = paginate(base_query(), 5, 10, None, ALLOWLIST, session)
    assert len(r["items"]) == 1
    assert r["items"][0].id == 41


def test_paginate_beyond_end(session):
    r = paginate(base_query(), 9, 10, None, ALLOWLIST, session)
    assert r["items"] == []
    assert r["total"] == 41 and r["total_pages"] == 5


def test_paginate_total_pages_math(session):
    assert paginate(base_query(), 1, 10, None, ALLOWLIST, session)["total_pages"] == 5
    empty = paginate(select(Widget).where(Widget.id > 999), 1, 10, None, ALLOWLIST, session)
    assert empty["total"] == 0 and empty["total_pages"] == 0 and empty["items"] == []


def test_paginate_partition_no_dup_no_gap(session):
    seen = []
    for p in range(1, 5 + 1):
        r = paginate(base_query(), p, 10, None, ALLOWLIST, session)
        seen.extend(w.id for w in r["items"])
    assert seen == list(range(1, 42))


# ── Filtering is applied before count ────────────────────────────────────────

def test_paginate_counts_after_filters(session):
    stmt = base_query().where(Widget.id <= 7)
    r = paginate(stmt, 1, 3, None, ALLOWLIST, session)
    assert r["total"] == 7 and r["total_pages"] == 3 and len(r["items"]) == 3


# ── Sorting ──────────────────────────────────────────────────────────────────

def test_sort_uses_allowlist_asc(session):
    r = paginate(base_query(), 1, 10, SortSpec(sort="name", order="asc"), ALLOWLIST, session)
    names = [w.name for w in r["items"]]
    assert names == sorted(names)
    # tie-break: ascending id within equal names
    ids_for_min = [w.id for w in r["items"] if w.name == names[0]]
    assert ids_for_min == sorted(ids_for_min)


def test_sort_desc(session):
    r = paginate(base_query(), 1, 41, SortSpec(sort="name", order="desc"), ALLOWLIST, session)
    names = [w.name for w in r["items"]]
    assert names == sorted(names, reverse=True)


def test_sort_deterministic_repeatability(session):
    s = SortSpec(sort="name", order="asc")
    r1 = paginate(base_query(), 2, 10, s, ALLOWLIST, session)
    r2 = paginate(base_query(), 2, 10, s, ALLOWLIST, session)
    assert [w.id for w in r1["items"]] == [w.id for w in r2["items"]]


def test_sort_unknown_key_raises_400(session):
    with pytest.raises(HTTPException) as exc:
        paginate(base_query(), 1, 10, SortSpec(sort="password"), ALLOWLIST, session)
    assert exc.value.status_code == 400
    assert "not sortable" in exc.value.detail.lower() or "is not sortable" in exc.value.detail.lower()


def test_sort_none_applies_pk_order_only(session):
    r = paginate(base_query(), 1, 41, None, ALLOWLIST, session)
    assert [w.id for w in r["items"]] == sorted(w.id for w in r["items"])


# ── Schema contract ──────────────────────────────────────────────────────────

def test_paginated_response_generic_shape():
    from pydantic import BaseModel

    from app.schemas.pagination import PaginatedResponse

    class ItemOut(BaseModel):
        id: int

    resp = PaginatedResponse[ItemOut](
        items=[ItemOut(id=1)], total=1, page=1, page_size=10, total_pages=1
    )
    assert resp.model_dump() == {
        "items": [{"id": 1}],
        "total": 1,
        "page": 1,
        "page_size": 10,
        "total_pages": 1,
    }
