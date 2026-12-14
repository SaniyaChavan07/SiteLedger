"""
Direct expense recording workflow tests.

Covers:
1. POST /api/v1/expenses as admin → approval_status == "RECORDED" (not DRAFT).
2. POST /api/v1/expenses/{id}/payments against a RECORDED expense → HTTP 201.
3. POST /api/v1/expenses/{id}/payments against a DRAFT expense → HTTP 400.
"""

import pytest
from decimal import Decimal
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.expense import Expense, ApprovalStatus
from app.models.expense_category import ExpenseCategory
from app.models.site import Site
from app.models.site_type import SiteType
from app.models.supplier import Supplier
from app.models.user import User, UserRole
from tests.conftest import auth_header, make_user


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture()
def site_type(db: Session) -> SiteType:
    st = SiteType(name="Construction", is_active=True)
    db.add(st)
    db.flush()
    return st


@pytest.fixture()
def site(db: Session, site_type: SiteType) -> Site:
    s = Site(
        name="Test Site Alpha",
        site_code="TSA-001",
        site_type_id=site_type.id,
        is_active=True,
    )
    db.add(s)
    db.flush()
    return s


@pytest.fixture()
def supplier(db: Session) -> Supplier:
    sup = Supplier(name="Acme Supplies", is_active=True)
    db.add(sup)
    db.flush()
    return sup


@pytest.fixture()
def category(db: Session) -> ExpenseCategory:
    cat = ExpenseCategory(name="Materials", is_active=True)
    db.add(cat)
    db.flush()
    return cat


@pytest.fixture()
def admin_user(db: Session) -> User:
    return make_user(db, email="admin_wf@test.local", role=UserRole.ADMIN)


def _expense_payload(site: Site, supplier: Supplier, category: ExpenseCategory) -> dict:
    """Minimal valid POST body for /api/v1/expenses."""
    return {
        "site_id": site.id,
        "supplier_id": supplier.id,
        "category_id": category.id,
        "additional_charges": "0.00",
        "items": [
            {
                "item_name": "Cement bags",
                "unit": "bag",
                "quantity": "10",
                "unit_price": "250.00",
            }
        ],
    }


# ---------------------------------------------------------------------------
# Test 1 — Admin-created expense is RECORDED, not DRAFT
# ---------------------------------------------------------------------------

class TestAdminExpenseCreation:
    def test_admin_post_expense_returns_recorded_status(
        self,
        client: TestClient,
        db: Session,
        admin_user: User,
        site: Site,
        supplier: Supplier,
        category: ExpenseCategory,
    ):
        payload = _expense_payload(site, supplier, category)
        response = client.post(
            "/api/v1/expenses",
            json=payload,
            headers=auth_header(admin_user),
        )

        assert response.status_code == 201, response.text
        body = response.json()
        assert body["approval_status"] == "RECORDED", (
            f"Expected RECORDED but got {body['approval_status']!r}"
        )

    def test_admin_post_expense_calculates_total_correctly(
        self,
        client: TestClient,
        db: Session,
        admin_user: User,
        site: Site,
        supplier: Supplier,
        category: ExpenseCategory,
    ):
        """Totals are backend-calculated; verify they match item data."""
        payload = _expense_payload(site, supplier, category)
        response = client.post(
            "/api/v1/expenses",
            json=payload,
            headers=auth_header(admin_user),
        )

        assert response.status_code == 201, response.text
        body = response.json()
        # 10 bags × 250.00 = 2500.00 subtotal, 0.00 additional_charges
        assert Decimal(body["subtotal"]) == Decimal("2500.00")
        assert Decimal(body["total_amount"]) == Decimal("2500.00")


# ---------------------------------------------------------------------------
# Test 2 — Payment against a RECORDED expense succeeds (HTTP 201)
# ---------------------------------------------------------------------------

class TestPaymentAgainstRecordedExpense:
    def test_payment_on_recorded_expense_returns_201(
        self,
        client: TestClient,
        db: Session,
        admin_user: User,
        site: Site,
        supplier: Supplier,
        category: ExpenseCategory,
    ):
        # Create the expense via the API so it gets RECORDED status
        create_resp = client.post(
            "/api/v1/expenses",
            json=_expense_payload(site, supplier, category),
            headers=auth_header(admin_user),
        )
        assert create_resp.status_code == 201, create_resp.text
        expense_id = create_resp.json()["id"]
        assert create_resp.json()["approval_status"] == "RECORDED"

        # Record a payment against it
        payment_payload = {
            "amount": "1000.00",
            "payment_method": "CASH",
        }
        payment_resp = client.post(
            f"/api/v1/expenses/{expense_id}/payments",
            json=payment_payload,
            headers=auth_header(admin_user),
        )

        assert payment_resp.status_code == 201, payment_resp.text
        body = payment_resp.json()
        assert body["expense_id"] == expense_id
        assert Decimal(body["amount"]) == Decimal("1000.00")
        assert body["payment_mode"] == "CASH"


# ---------------------------------------------------------------------------
# Test 3 — Payment against a DRAFT expense fails with HTTP 400
# ---------------------------------------------------------------------------

class TestPaymentAgainstDraftExpense:
    def _create_draft_expense(
        self,
        db: Session,
        admin_user: User,
        site: Site,
        supplier: Supplier,
        category: ExpenseCategory,
    ) -> Expense:
        """Insert a DRAFT expense directly into the DB (bypassing the router)."""
        expense = Expense(
            site_id=site.id,
            supplier_id=supplier.id,
            category_id=category.id,
            created_by=admin_user.id,
            expense_number="EXP-DRAFT-001",
            additional_charges=Decimal("0.00"),
            subtotal=Decimal("500.00"),
            total_amount=Decimal("500.00"),
            approval_status=ApprovalStatus.DRAFT,
        )
        db.add(expense)
        db.flush()
        return expense

    def test_payment_on_draft_expense_returns_400(
        self,
        client: TestClient,
        db: Session,
        admin_user: User,
        site: Site,
        supplier: Supplier,
        category: ExpenseCategory,
    ):
        draft = self._create_draft_expense(db, admin_user, site, supplier, category)

        payment_payload = {
            "amount": "100.00",
            "payment_method": "CASH",
        }
        response = client.post(
            f"/api/v1/expenses/{draft.id}/payments",
            json=payment_payload,
            headers=auth_header(admin_user),
        )

        assert response.status_code == 400, response.text
        # The error detail should indicate the status constraint
        detail = response.json().get("detail", "")
        assert "APPROVED" in detail or "RECORDED" in detail, (
            f"Unexpected error detail: {detail!r}"
        )
