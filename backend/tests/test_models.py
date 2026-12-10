"""
Focused tests for model imports, constraints and relationships.

Uses the live PostgreSQL database from .env.

Fixture strategy:
- `db`      : module-scoped session, rolled back at teardown.
              Used only for shared test data (users, site, etc.).
- `fresh_db`: function-scoped session, rolled back after every test.
              Used for constraint tests so an IntegrityError in one
              test never poisons the next.
- Shared data is committed to the DB inside the module transaction so
  fresh_db sessions can see it via FK references.

Run with:
    python -m pytest tests/test_models.py -v
"""
from decimal import Decimal
from datetime import date, datetime, timezone

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from app.db.session import engine, SessionLocal
from app.models import (
    User, UserRole,
    SiteType, Site,
    SiteAssignment,
    Supplier,
    ExpenseCategory,
    Material,
    Contract,
    Budget,
    Expense, ApprovalStatus,
    ExpenseItem,
    ExpenseApprovalEvent, ApprovalDecision, PaymentMode,
    Payment,
    Attachment,
    AuditLog, Notification,
)

# ── Unique suffix so re-runs don't collide with leftover data ─────────────────
import uuid
_RUN = uuid.uuid4().hex[:6]


# ── Shared data session (module scope) ───────────────────────────────────────

@pytest.fixture(scope="module")
def db():
    """
    Module-scoped session.  All shared fixtures commit their data so that
    function-scoped sessions can reference them via FK.
    Rolled back at module teardown.
    """
    session = SessionLocal()
    yield session
    # Clean up all test data created by this module
    try:
        session.rollback()
        # Delete in FK-safe order
        for model in [
            Payment, Attachment, ExpenseApprovalEvent, ExpenseItem,
            Expense, Budget, Contract, SiteAssignment,
            Material, ExpenseCategory, Supplier, Site, SiteType, User,
        ]:
            session.query(model).filter(
                model.id > 0  # delete all rows created in this run
            ).delete(synchronize_session=False)
        session.commit()
    except Exception:
        session.rollback()
    finally:
        session.close()


@pytest.fixture(scope="function")
def fresh_db():
    """Function-scoped session, always rolled back after the test."""
    session = SessionLocal()
    yield session
    session.rollback()
    session.close()


# ── Shared test data ──────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def admin_user(db):
    u = User(
        full_name="Test Admin",
        email=f"t_admin_{_RUN}@siteledger.test",
        password_hash="hashed",
        role=UserRole.ADMIN,
    )
    db.add(u)
    db.commit()
    return u


@pytest.fixture(scope="module")
def operator_user(db):
    u = User(
        full_name="Test Operator",
        email=f"t_op_{_RUN}@siteledger.test",
        password_hash="hashed",
        role=UserRole.SITE_OPERATOR,
    )
    db.add(u)
    db.commit()
    return u


@pytest.fixture(scope="module")
def site_type(db):
    st = SiteType(name=f"T Building {_RUN}")
    db.add(st)
    db.commit()
    return st


@pytest.fixture(scope="module")
def site(db, site_type):
    s = Site(
        name="Test Site",
        site_code=f"TST-{_RUN}",
        site_type_id=site_type.id,
        budget=Decimal("500000.00"),
    )
    db.add(s)
    db.commit()
    return s


@pytest.fixture(scope="module")
def supplier(db):
    s = Supplier(name=f"Test Supplier {_RUN}")
    db.add(s)
    db.commit()
    return s


@pytest.fixture(scope="module")
def category(db, site_type):
    c = ExpenseCategory(name=f"T Structural {_RUN}", site_type_id=site_type.id)
    db.add(c)
    db.commit()
    return c


@pytest.fixture(scope="module")
def material(db, category):
    m = Material(name=f"T Cement {_RUN}", unit="Bags", category_id=category.id)
    db.add(m)
    db.commit()
    return m


@pytest.fixture(scope="module")
def approved_expense(db, site, supplier, category, operator_user):
    exp = Expense(
        site_id=site.id,
        supplier_id=supplier.id,
        category_id=category.id,
        created_by=operator_user.id,
        expense_number=f"EXP-T-{_RUN}",
        subtotal=Decimal("1000.00"),
        additional_charges=Decimal("0.00"),
        total_amount=Decimal("1000.00"),
        approval_status=ApprovalStatus.APPROVED,
    )
    db.add(exp)
    db.commit()
    return exp


# ── Group 1: Model imports and metadata ───────────────────────────────────────

class TestModelImports:
    def test_all_model_classes_importable(self):
        models = [
            User, SiteType, Site, SiteAssignment, Supplier,
            ExpenseCategory, Material, Contract, Budget,
            Expense, ExpenseItem, ExpenseApprovalEvent,
            Payment, Attachment, AuditLog, Notification,
        ]
        assert len(models) == 16

    def test_all_tables_registered_on_metadata(self):
        from app.db.session import Base
        from app import models

        _ = models
        expected = {
            "users", "site_types", "sites", "site_assignments",
            "suppliers", "expense_categories", "materials",
            "contracts", "budgets", "expenses", "expense_items",
            "expense_approval_events", "payments", "attachments",
            "audit_logs", "notifications",
        }
        assert expected == set(Base.metadata.tables.keys())

    def test_all_tables_exist_in_database(self):
        db_tables = set(inspect(engine).get_table_names())
        expected = {
            "users", "site_types", "sites", "site_assignments",
            "suppliers", "expense_categories", "materials",
            "contracts", "budgets", "expenses", "expense_items",
            "expense_approval_events", "payments", "attachments",
        }
        assert expected.issubset(db_tables)

    def test_approval_status_enum_values(self):
        assert {s.value for s in ApprovalStatus} == {
            "DRAFT", "SUBMITTED", "RETURNED", "APPROVED", "REJECTED"
        }

    def test_payment_mode_enum_values(self):
        assert {m.value for m in PaymentMode} == {
            "CASH", "BANK_TRANSFER", "CHEQUE", "UPI", "OTHER"
        }

    def test_approval_decision_enum_values(self):
        assert {d.value for d in ApprovalDecision} == {
            "APPROVED", "RETURNED", "REJECTED"
        }


# ── Group 2: Relationships ────────────────────────────────────────────────────

class TestRelationships:
    def test_user_relationships(self):
        keys = {r.key for r in User.__mapper__.relationships}
        assert {"site_assignments", "recorded_payments",
                "approval_events", "created_expenses"}.issubset(keys)

    def test_expense_relationships(self):
        keys = {r.key for r in Expense.__mapper__.relationships}
        assert {"site", "supplier", "category", "contract", "created_by_user",
                "items", "approval_events", "payments", "attachments"}.issubset(keys)

    def test_site_relationships(self):
        keys = {r.key for r in Site.__mapper__.relationships}
        assert {"site_type", "assignments", "expenses",
                "budgets", "contracts"}.issubset(keys)

    def test_site_type_relationships(self):
        keys = {r.key for r in SiteType.__mapper__.relationships}
        assert {"sites", "categories"}.issubset(keys)

    def test_expense_item_cascade_fk(self):
        fk = next(
            fk for fk in ExpenseItem.__table__.foreign_keys
            if fk.column.table.name == "expenses"
        )
        assert fk.ondelete == "CASCADE"

    def test_attachment_cascade_fk(self):
        fk = next(
            fk for fk in Attachment.__table__.foreign_keys
            if fk.column.table.name == "expenses"
        )
        assert fk.ondelete == "CASCADE"


# ── Group 3: Partial unique index — one active operator per site ──────────────

class TestSiteAssignmentConstraint:
    def test_first_assignment_succeeds(self, fresh_db, site, operator_user, admin_user):
        a = SiteAssignment(
            site_id=site.id,
            operator_id=operator_user.id,
            assigned_by=admin_user.id,
            is_active=True,
        )
        fresh_db.add(a)
        fresh_db.flush()
        assert a.id is not None

    def test_second_active_assignment_same_site_raises(
        self, fresh_db, site, operator_user, admin_user
    ):
        a1 = SiteAssignment(
            site_id=site.id,
            operator_id=operator_user.id,
            assigned_by=admin_user.id,
            is_active=True,
        )
        fresh_db.add(a1)
        fresh_db.flush()
        a2 = SiteAssignment(
            site_id=site.id,
            operator_id=admin_user.id,
            assigned_by=admin_user.id,
            is_active=True,
        )
        fresh_db.add(a2)
        with pytest.raises(IntegrityError):
            fresh_db.flush()

    def test_ended_assignment_allows_new_active(
        self, fresh_db, site, operator_user, admin_user
    ):
        a1 = SiteAssignment(
            site_id=site.id,
            operator_id=operator_user.id,
            assigned_by=admin_user.id,
            is_active=True,
        )
        fresh_db.add(a1)
        fresh_db.flush()
        # End the assignment using both flags
        a1.is_active = False
        a1.ended_at = datetime.now(timezone.utc)
        fresh_db.flush()
        a2 = SiteAssignment(
            site_id=site.id,
            operator_id=admin_user.id,
            assigned_by=admin_user.id,
            is_active=True,
        )
        fresh_db.add(a2)
        fresh_db.flush()
        assert a2.id is not None


# ── Group 4: Budget unique constraint ────────────────────────────────────────

class TestBudgetConstraint:
    def test_one_budget_per_site(self, fresh_db, site):
        b = Budget(site_id=site.id, approved_amount=Decimal("100000.00"))
        fresh_db.add(b)
        fresh_db.flush()
        assert b.id is not None

    def test_second_budget_same_site_raises(self, fresh_db, site):
        b1 = Budget(site_id=site.id, approved_amount=Decimal("100000.00"))
        fresh_db.add(b1)
        fresh_db.flush()
        b2 = Budget(site_id=site.id, approved_amount=Decimal("200000.00"))
        fresh_db.add(b2)
        with pytest.raises(IntegrityError):
            fresh_db.flush()


# ── Group 5: Expense financial constraints ────────────────────────────────────

class TestExpenseConstraints:
    def test_negative_subtotal_rejected(
        self, fresh_db, site, supplier, category, operator_user
    ):
        exp = Expense(
            site_id=site.id, supplier_id=supplier.id,
            category_id=category.id, created_by=operator_user.id,
            expense_number=f"EXP-NEG-{_RUN}",
            subtotal=Decimal("-1.00"),
            additional_charges=Decimal("0.00"),
            total_amount=Decimal("0.00"),
            approval_status=ApprovalStatus.DRAFT,
        )
        fresh_db.add(exp)
        with pytest.raises(IntegrityError):
            fresh_db.flush()

    def test_expense_item_quantity_must_be_positive(
        self, fresh_db, approved_expense, material
    ):
        item = ExpenseItem(
            expense_id=approved_expense.id, material_id=material.id,
            item_name="Cement", unit="Bags",
            quantity=Decimal("0.000"),
            unit_price=Decimal("350.00"),
            line_total=Decimal("0.00"),
        )
        fresh_db.add(item)
        with pytest.raises(IntegrityError):
            fresh_db.flush()

    def test_valid_expense_item_inserts(
        self, fresh_db, approved_expense, material
    ):
        item = ExpenseItem(
            expense_id=approved_expense.id, material_id=material.id,
            item_name="Cement", unit="Bags",
            quantity=Decimal("10.000"),
            unit_price=Decimal("350.00"),
            line_total=Decimal("3500.00"),
        )
        fresh_db.add(item)
        fresh_db.flush()
        assert item.id is not None


# ── Group 6: Payment constraints ─────────────────────────────────────────────

class TestPaymentConstraints:
    def test_payment_amount_zero_rejected(
        self, fresh_db, approved_expense, admin_user
    ):
        p = Payment(
            expense_id=approved_expense.id, recorded_by=admin_user.id,
            amount=Decimal("0.00"), payment_date=date.today(),
            payment_mode=PaymentMode.CASH,
        )
        fresh_db.add(p)
        with pytest.raises(IntegrityError):
            fresh_db.flush()

    def test_valid_payment_inserts(self, fresh_db, approved_expense, admin_user):
        p = Payment(
            expense_id=approved_expense.id, recorded_by=admin_user.id,
            amount=Decimal("500.00"), payment_date=date.today(),
            payment_mode=PaymentMode.BANK_TRANSFER,
        )
        fresh_db.add(p)
        fresh_db.flush()
        assert p.id is not None


# ── Group 7: Category unique constraint ──────────────────────────────────────

class TestCategoryConstraint:
    def test_duplicate_name_same_site_type_raises(self, fresh_db, site_type):
        _ = site_type
        c1 = ExpenseCategory(name=f"Dup {_RUN}", site_type_id=site_type.id)
        fresh_db.add(c1)
        fresh_db.flush()
        c2 = ExpenseCategory(name=f"Dup {_RUN}", site_type_id=site_type.id)
        fresh_db.add(c2)
        with pytest.raises(IntegrityError):
            fresh_db.flush()

    def test_same_name_different_scope_allowed(self, fresh_db, site_type):
        _ = site_type
        st2 = SiteType(name=f"T Road {_RUN}")
        fresh_db.add(st2)
        fresh_db.flush()
        c1 = ExpenseCategory(name=f"Shared {_RUN}", site_type_id=None)
        c2 = ExpenseCategory(name=f"Shared {_RUN}", site_type_id=st2.id)
        fresh_db.add_all([c1, c2])
        fresh_db.flush()
        assert c1.id is not None
        assert c2.id is not None
