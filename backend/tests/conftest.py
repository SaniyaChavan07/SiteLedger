"""
Shared pytest fixtures for authentication and authorization tests.

Uses a dedicated PostgreSQL test database (TEST_DATABASE_URL from .env).
Never touches the development database.

Isolation strategy (SQLAlchemy 2.x compatible):
- A module-scoped session commits shared schema-level data once.
- Each test function gets a fresh session that is rolled back after the test.
- The TestClient overrides get_db to use the same per-test session so HTTP
  requests see the test data without committing to the real DB.

SQLAlchemy 2.x note: Session(bind=connection) is removed. We use
Session(bind=engine) and manage isolation via explicit rollback.
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import get_db
from app.main import app
from app.models import (
    Budget,
    Expense,
    ExpenseCategory,
    ExpenseItem,
    Site,
    SiteAssignment,
    SiteType,
    Supplier,
    User,
    UserRole,
    ApprovalStatus,
)

assert settings.test_database_url, "TEST_DATABASE_URL must be set in .env"

test_engine = create_engine(settings.test_database_url, pool_pre_ping=True)


# ── Per-test session with rollback isolation ──────────────────────────────────

@pytest.fixture()
def db():
    """
    Opens a connection, begins a transaction, and yields a Session bound to
    that connection.  Any commit() inside a router only releases a savepoint;
    the outer transaction is rolled back at teardown so every test is isolated.
    """
    connection = test_engine.connect()
    connection.begin()  # outer transaction — never committed

    session = Session(bind=connection)

    # Intercept session.commit() so it flushes + creates a new savepoint
    # instead of committing the outer transaction.
    @event.listens_for(session, "after_transaction_end")
    def restart_savepoint(session, transaction):
        if transaction.nested and not transaction._parent.nested:
            session.begin_nested()

    session.begin_nested()  # first savepoint

    yield session

    session.close()
    connection.rollback()  # roll back everything
    connection.close()


# ── Override FastAPI's get_db so HTTP calls use the same session ──────────────

@pytest.fixture()
def client(db):
    def _override():
        yield db

    app.dependency_overrides[get_db] = _override
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.pop(get_db, None)


# ── User fixtures ─────────────────────────────────────────────────────────────

@pytest.fixture()
def admin_user(db) -> User:
    user = User(
        full_name="Test Admin",
        email="admin@test.example.com",
        password_hash=hash_password("Admin@123"),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


@pytest.fixture()
def operator_user(db) -> User:
    user = User(
        full_name="Test Operator",
        email="operator@test.example.com",
        password_hash=hash_password("Operator@123"),
        role=UserRole.SITE_OPERATOR,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


@pytest.fixture()
def inactive_user(db) -> User:
    user = User(
        full_name="Inactive User",
        email="inactive@test.example.com",
        password_hash=hash_password("Inactive@123"),
        role=UserRole.SITE_OPERATOR,
        is_active=False,
    )
    db.add(user)
    db.flush()
    return user


# ── Site fixtures ─────────────────────────────────────────────────────────────

@pytest.fixture()
def site_type(db) -> SiteType:
    st = SiteType(name="Test Building Type")
    db.add(st)
    db.flush()
    return st


@pytest.fixture()
def active_site(db, site_type) -> Site:
    site = Site(
        name="Active Test Site",
        site_code="ACT-001",
        site_type_id=site_type.id,
        is_active=True,
    )
    db.add(site)
    db.flush()
    return site


@pytest.fixture()
def inactive_site(db, site_type) -> Site:
    site = Site(
        name="Inactive Test Site",
        site_code="INACT-001",
        site_type_id=site_type.id,
        is_active=False,
    )
    db.add(site)
    db.flush()
    return site


# ── Assignment fixtures ───────────────────────────────────────────────────────

@pytest.fixture()
def active_assignment(db, active_site, operator_user, admin_user) -> SiteAssignment:
    a = SiteAssignment(
        site_id=active_site.id,
        operator_id=operator_user.id,
        assigned_by=admin_user.id,
        is_active=True,
        ended_at=None,
    )
    db.add(a)
    db.flush()
    return a


@pytest.fixture()
def ended_assignment(db, active_site, operator_user, admin_user) -> SiteAssignment:
    from datetime import datetime, timezone
    a = SiteAssignment(
        site_id=active_site.id,
        operator_id=operator_user.id,
        assigned_by=admin_user.id,
        is_active=False,
        ended_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
    )
    db.add(a)
    db.flush()
    return a


# ── Token helpers ─────────────────────────────────────────────────────────────

@pytest.fixture()
def admin_token(admin_user) -> str:
    from app.core.security import create_access_token
    token, _ = create_access_token(admin_user.id)
    return token


@pytest.fixture()
def operator_token(operator_user) -> str:
    from app.core.security import create_access_token
    token, _ = create_access_token(operator_user.id)
    return token


# ── Supplier / category / budget fixtures ─────────────────────────────────────

@pytest.fixture()
def supplier(db) -> Supplier:
    s = Supplier(name="Test Supplier Co")
    db.add(s)
    db.flush()
    return s


@pytest.fixture()
def category(db) -> ExpenseCategory:
    c = ExpenseCategory(name="Test Category")
    db.add(c)
    db.flush()
    return c


@pytest.fixture()
def budget(db, active_site) -> Budget:
    from decimal import Decimal
    b = Budget(site_id=active_site.id, approved_amount=Decimal("500000.00"))
    db.add(b)
    db.flush()
    return b


# ── Expense fixtures ──────────────────────────────────────────────────────────

@pytest.fixture()
def draft_expense(db, active_site, supplier, category, operator_user, admin_user) -> Expense:
    """A DRAFT expense owned by operator_user with one line item."""
    from decimal import Decimal
    # operator needs an active assignment
    a = SiteAssignment(
        site_id=active_site.id,
        operator_id=operator_user.id,
        assigned_by=admin_user.id,
        is_active=True,
    )
    db.add(a)
    db.flush()

    exp = Expense(
        site_id=active_site.id,
        supplier_id=supplier.id,
        category_id=category.id,
        created_by=operator_user.id,
        expense_number="EXP-FIXTURE-01",
        subtotal=Decimal("1000.00"),
        additional_charges=Decimal("0.00"),
        total_amount=Decimal("1000.00"),
        approval_status=ApprovalStatus.DRAFT,
    )
    db.add(exp)
    db.flush()

    item = ExpenseItem(
        expense_id=exp.id,
        item_name="Cement",
        unit="Bags",
        quantity=Decimal("10.000"),
        unit_price=Decimal("100.00"),
        line_total=Decimal("1000.00"),
    )
    db.add(item)
    db.flush()
    return exp


@pytest.fixture()
def submitted_expense(db, active_site, supplier, category, operator_user, admin_user) -> Expense:
    """A SUBMITTED expense owned by operator_user."""
    from decimal import Decimal
    from datetime import datetime, timezone
    a = SiteAssignment(
        site_id=active_site.id,
        operator_id=operator_user.id,
        assigned_by=admin_user.id,
        is_active=True,
    )
    db.add(a)
    db.flush()

    exp = Expense(
        site_id=active_site.id,
        supplier_id=supplier.id,
        category_id=category.id,
        created_by=operator_user.id,
        expense_number="EXP-FIXTURE-02",
        subtotal=Decimal("2000.00"),
        additional_charges=Decimal("0.00"),
        total_amount=Decimal("2000.00"),
        approval_status=ApprovalStatus.SUBMITTED,
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(exp)
    db.flush()

    db.add(ExpenseItem(
        expense_id=exp.id,
        item_name="Steel",
        unit="MT",
        quantity=Decimal("1.000"),
        unit_price=Decimal("2000.00"),
        line_total=Decimal("2000.00"),
    ))
    db.flush()
    return exp


@pytest.fixture()
def approved_expense(db, active_site, supplier, category, operator_user, admin_user) -> Expense:
    """An APPROVED expense owned by operator_user."""
    from decimal import Decimal
    from datetime import datetime, timezone
    from app.models import ExpenseApprovalEvent, ApprovalDecision
    a = SiteAssignment(
        site_id=active_site.id,
        operator_id=operator_user.id,
        assigned_by=admin_user.id,
        is_active=True,
    )
    db.add(a)
    db.flush()

    exp = Expense(
        site_id=active_site.id,
        supplier_id=supplier.id,
        category_id=category.id,
        created_by=operator_user.id,
        expense_number="EXP-FIXTURE-03",
        subtotal=Decimal("5000.00"),
        additional_charges=Decimal("0.00"),
        total_amount=Decimal("5000.00"),
        approval_status=ApprovalStatus.APPROVED,
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(exp)
    db.flush()

    db.add(ExpenseItem(
        expense_id=exp.id,
        item_name="Bricks",
        unit="Nos",
        quantity=Decimal("500.000"),
        unit_price=Decimal("10.00"),
        line_total=Decimal("5000.00"),
    ))
    db.add(ExpenseApprovalEvent(
        expense_id=exp.id,
        admin_id=admin_user.id,
        decision=ApprovalDecision.APPROVED,
    ))
    db.flush()
    return exp


@pytest.fixture()
def second_operator(db, admin_user) -> User:
    """A second operator user with no site assignments."""
    _ = admin_user
    user = User(
        full_name="Second Operator",
        email="op2@test.example.com",
        password_hash=hash_password("Op2@123"),
        role=UserRole.SITE_OPERATOR,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


@pytest.fixture()
def second_operator_token(second_operator) -> str:
    from app.core.security import create_access_token
    token, _ = create_access_token(second_operator.id)
    return token
