"""
Property-based tests (Hypothesis) for the pagination service.

Implements design Correctness Properties 1 and 6 against a real PostgreSQL
test database (TEST_DATABASE_URL — never SQLite, never the dev database).

Isolation: a dedicated `pagination_props` schema is created once per module
run and dropped at teardown. Each Hypothesis example seeds a throwaway
`prop_rows` table (SQLAlchemy Core table, per-module metadata) inside an
uncommitted session, so nothing persists beyond the example.

- Property 1 (page partition): concatenating items across all pages equals
  exactly the full filtered set — no duplicates, no omissions.
  **Validates: Requirements 8.2, 8.5, 9.6**
- Property 6 (page-size bounds): effective page size clamped to [1, 100];
  total_pages == ceil(total / effective_page_size), 0 when total == 0.
  **Validates: Requirements 8.3, 8.2**
"""
import math

from hypothesis import given, settings, strategies as st
from sqlalchemy import Boolean, Column, Integer, MetaData, String, Table, create_engine, text
from sqlalchemy.orm import Session, registry

from app.core.config import settings as app_settings
from app.services.pagination import MAX_PAGE_SIZE, MIN_PAGE_SIZE, SortSpec, paginate

assert app_settings.test_database_url, "TEST_DATABASE_URL must be set in .env"

SCHEMA_NAME = "pagination_props"

# Throwaway model for this suite only.
prop_metadata = MetaData()
prop_rows = Table(
    "prop_rows",
    prop_metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("name", String(50), nullable=False),
    Column("value", Integer, nullable=False),
    Column("flag", Boolean, nullable=False, default=True),
)


class PropRow:
    """ORM class mapped imperatively onto the throwaway table."""


prop_registry = registry(metadata=prop_metadata)
prop_registry.map_imperatively(PropRow, prop_rows)

SORT_ALLOWLIST = {
    "name": PropRow.name,
    "value": PropRow.value,
    "id": PropRow.id,
}

_engine = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(
            app_settings.test_database_url,
            pool_pre_ping=True,
            connect_args={"options": f"-csearch_path={SCHEMA_NAME}"},
        )
    return _engine


def setup_module(module):
    _ = module
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA_NAME} CASCADE"))
        conn.execute(text(f"CREATE SCHEMA {SCHEMA_NAME}"))
    prop_metadata.create_all(engine)


def teardown_module(module):
    _ = module
    engine = get_engine()
    with engine.begin() as conn:
        conn.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA_NAME} CASCADE"))
    engine.dispose()
    global _engine
    _engine = None


# ── Generators ────────────────────────────────────────────────────────────────

ROW_STRATEGY = st.tuples(
    st.text(alphabet="abcdefghij", min_size=1, max_size=5),
    st.integers(min_value=-1000, max_value=1000),
    st.booleans(),
)

DATASET_STRATEGY = st.lists(ROW_STRATEGY, min_size=0, max_size=40)

SORT_KEY_STRATEGY = st.sampled_from([None, "name", "value", "id"])
ORDER_STRATEGY = st.sampled_from(["asc", "desc"])
FILTER_STRATEGY = st.one_of(st.none(), st.booleans())


def seed_rows(session, rows):
    session.execute(text("TRUNCATE TABLE prop_rows"))
    if rows:
        session.execute(
            prop_rows.insert(),
            [{"name": n, "value": v, "flag": f} for (n, v, f) in rows],
        )
        session.flush()


# ── Property 1: page partition ────────────────────────────────────────────────

@settings(max_examples=100)
@given(
    rows=DATASET_STRATEGY,
    page_size=st.integers(min_value=1, max_value=100),
    sort_key=SORT_KEY_STRATEGY,
    order=ORDER_STRATEGY,
    flag=FILTER_STRATEGY,
)
def test_property_1_page_partition(rows, page_size, sort_key, order, flag):
    """
    Concatenating items across every page of a filtered, sorted query equals
    exactly the full filtered set — no duplicates, no omissions.
    **Validates: Requirements 8.2, 8.5, 9.6**
    """
    from sqlalchemy import select as sa_select

    session = Session(bind=get_engine())
    try:
        seed_rows(session, rows)

        query = sa_select(PropRow)
        if flag is not None:
            query = query.where(PropRow.flag == flag)

        sort = SortSpec(sort=sort_key, order=order) if sort_key is not None else None

        first = paginate(query, 1, page_size, sort, SORT_ALLOWLIST, session)
        total = first["total"]

        # Reference: the full filtered set fetched directly.
        all_rows = session.scalars(query).all()
        expected = {r.id for r in all_rows}

        collected_ids = []
        collected_names = []
        for page in range(1, first["total_pages"] + 1):
            result = paginate(query, page, page_size, sort, SORT_ALLOWLIST, session)
            assert result["total"] == total
            assert result["page"] == page
            assert result["page_size"] == max(MIN_PAGE_SIZE, min(page_size, MAX_PAGE_SIZE))
            ids = [row.id for row in result["items"]]
            names = [row.name for row in result["items"]]
            # A single page never exceeds the effective page size.
            assert len(ids) <= result["page_size"]
            # Pages past the last page are empty (idempotent to over-fetch).
            collected_ids.extend(ids)
            collected_names.extend(names)

        # Exact partition: same multiset of rows, no duplicates, no omissions.
        assert len(collected_ids) == total
        assert set(collected_ids) == expected
        assert len(set(collected_ids)) == len(collected_ids)  # no duplicates
        # Row content also matches exactly (name attached to each id).
        name_by_id = {r.id: r.name for r in all_rows}
        for rid, name in zip(collected_ids, collected_names):
            assert name_by_id[rid] == name
        session.rollback()
    finally:
        session.close()


# ── Property 6: page-size bounds ───────────────────────────────────────────────

@settings(max_examples=100)
@given(
    rows=DATASET_STRATEGY,
    requested_page_size=st.integers(min_value=-50, max_value=300),
    sort_key=SORT_KEY_STRATEGY,
    order=ORDER_STRATEGY,
    flag=FILTER_STRATEGY,
)
def test_property_6_page_size_bounds(rows, requested_page_size, sort_key, order, flag):
    """
    For any requested page size, the effective page size is clamped to
    [1, 100]; total_pages == ceil(total / effective_page_size); 0 pages when
    total == 0. The first page never returns more than effective_page_size items.
    **Validates: Requirements 8.3, 8.2**
    """
    from sqlalchemy import select as sa_select

    session = Session(bind=get_engine())
    try:
        seed_rows(session, rows)

        query = sa_select(PropRow)
        if flag is not None:
            query = query.where(PropRow.flag == flag)

        sort = SortSpec(sort=sort_key, order=order) if sort_key is not None else None

        result = paginate(query, 1, requested_page_size, sort, SORT_ALLOWLIST, session)

        expected_effective = max(MIN_PAGE_SIZE, min(requested_page_size, MAX_PAGE_SIZE))
        assert MIN_PAGE_SIZE <= result["page_size"] <= MAX_PAGE_SIZE
        assert result["page_size"] == expected_effective

        total = result["total"]
        if total == 0:
            assert result["total_pages"] == 0
            assert result["items"] == []
        else:
            assert result["total_pages"] == math.ceil(total / expected_effective)
            assert len(result["items"]) == min(total, expected_effective)
        session.rollback()
    finally:
        session.close()
