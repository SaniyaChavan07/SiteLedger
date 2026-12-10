"""
Tests for:
  GET /api/v1/sites/{site_id}/expenses
  GET /api/v1/sites/{site_id}/activity

Coverage:
- Admin sees ALL expenses for the site, including those from past operators.
- Operator sees ONLY expenses they created (created_by == current_user.id).
- Operator gets 403 on GET /activity.
- Expense filters: date_from, date_to, supplier_id, category_id, approval_status.
- Pagination shape: items / total / page / page_size / total_pages.
- Activity timeline contains events from at least one source.
- Admin expense items include payment-derived fields (total_paid, outstanding,
  payment_status); operator items do NOT.
- Operator cannot sort by total_amount (admin-only alias → 400).
- 404 for unknown site.
- 401 for unauthenticated requests.
"""

from datetime import date, datetime, timezone
from decimal import Decimal

import pytest
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.models import (
    ApprovalDecision,
    ApprovalStatus,
    Expense,
    ExpenseApprovalEvent,
    ExpenseItem,
    Payment,
    PaymentMode,
    Site,
    SiteAssignment,
    Supplier,
    User,
    UserRole,
)
from app.core.security import hash_password


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────

def hdr(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def D(v) -> Decimal:
    return Decimal(str(v))


def _token(user: User) -> str:
    token, _ = create_access_token(user.id)
    return token


def _make_expense(
    db: Session,
    *,
    number: str,
    site: Site,
    supplier,
    category,
    created_by: User,
    amount: Decimal = Decimal("100.00"),
    status: ApprovalStatus = ApprovalStatus.DRAFT,
    created_at: datetime | None = None,
) -> Expense:
    exp = Expense(
        site_id=site.id,
        supplier_id=supplier.id,
        category_id=category.id,
        created_by=created_by.id,
        expense_number=number,
        subtotal=amount,
        additional_charges=Decimal("0.00"),
        total_amount=amount,
        approval_status=status,
    )
    db.add(exp)
    db.flush()
    if created_at is not None:
        exp.created_at = created_at
        db.flush()
    db.add(ExpenseItem(
        expense_id=exp.id,
        item_name="Test Item",
        unit="Nos",
        quantity=Decimal("1.000"),
        unit_price=amount,
        line_total=amount,
    ))
    db.flush()
    return exp


def _make_payment(
    db: Session,
    *,
    expense: Expense,
    admin: User,
    amount: Decimal,
) -> Payment:
    p = Payment(
        expense_id=expense.id,
        recorded_by=admin.id,
        amount=amount,
        payment_date=date(2024, 3, 1),
        payment_mode=PaymentMode.BANK_TRANSFER,
    )
    db.add(p)
    db.flush()
    return p


def _make_operator(db: Session, name: str, email: str) -> User:
    u = User(
        full_name=name,
        email=email,
        password_hash=hash_password("Test@1234"),
        role=UserRole.SITE_OPERATOR,
        is_active=True,
    )
    db.add(u)
    db.flush()
    return u


def _assign(db: Session, site: Site, operator: User, admin: User, *, active: bool = True) -> SiteAssignment:
    a = SiteAssignment(
        site_id=site.id,
        operator_id=operator.id,
        assigned_by=admin.id,
        is_active=active,
        ended_at=None if active else datetime(2023, 12, 31, tzinfo=timezone.utc),
    )
    db.add(a)
    db.flush()
    return a


def _get_expenses(client, token, site_id, **params):
    params.setdefault("page_size", 100)
    r = client.get(f"/api/v1/sites/{site_id}/expenses", params=params, headers=hdr(token))
    return r


def _get_activity(client, token, site_id, **params):
    params.setdefault("page_size", 100)
    r = client.get(f"/api/v1/sites/{site_id}/activity", params=params, headers=hdr(token))
    return r


# ─────────────────────────────────────────────────────────────────────────────
# Admin visibility
# ─────────────────────────────────────────────────────────────────────────────

class TestAdminExpenseVisibility:
    def test_admin_sees_all_expenses_on_site(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category,
    ):
        """Admin sees every expense for the site, regardless of which operator created it."""
        op1 = _make_operator(db, "Op One", "op1_hist@test.example.com")
        op2 = _make_operator(db, "Op Two", "op2_hist@test.example.com")

        exp1 = _make_expense(db, number="HIST-A-001", site=active_site,
                              supplier=supplier, category=category,
                              created_by=op1, amount=Decimal("100.00"))
        exp2 = _make_expense(db, number="HIST-A-002", site=active_site,
                              supplier=supplier, category=category,
                              created_by=op2, amount=Decimal("200.00"))

        r = _get_expenses(client, admin_token, active_site.id)
        assert r.status_code == 200, r.text
        ids = {item["id"] for item in r.json()["items"]}
        assert exp1.id in ids
        assert exp2.id in ids
        assert r.json()["total"] == 2

    def test_admin_expense_items_include_payment_fields(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category,
    ):
        """Admin-visible items carry total_paid, outstanding, payment_status."""
        op = _make_operator(db, "Op Pay", "op_pay@test.example.com")
        exp = _make_expense(db, number="HIST-A-003", site=active_site,
                             supplier=supplier, category=category,
                             created_by=op, amount=Decimal("1000.00"),
                             status=ApprovalStatus.APPROVED)
        _make_payment(db, expense=exp, admin=admin_user, amount=Decimal("400.00"))

        r = _get_expenses(client, admin_token, active_site.id)
        assert r.status_code == 200, r.text
        item = next(i for i in r.json()["items"] if i["id"] == exp.id)
        assert D(item["total_paid"]) == Decimal("400.00")
        assert D(item["outstanding"]) == Decimal("600.00")
        assert item["payment_status"] == "PARTIALLY_PAID"

    def test_admin_expenses_from_past_operators_visible(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category,
    ):
        """Expenses created by operators who are no longer assigned must still appear for admin."""
        past_op = _make_operator(db, "Past Op", "past_op@test.example.com")
        # Create expense when operator was active, then end assignment
        exp = _make_expense(db, number="HIST-A-004", site=active_site,
                             supplier=supplier, category=category,
                             created_by=past_op, amount=Decimal("500.00"))
        # (never assigned in this test - operator created expense directly)

        r = _get_expenses(client, admin_token, active_site.id)
        assert r.status_code == 200, r.text
        ids = {item["id"] for item in r.json()["items"]}
        assert exp.id in ids


# ─────────────────────────────────────────────────────────────────────────────
# Operator visibility — own expenses only
# ─────────────────────────────────────────────────────────────────────────────

class TestOperatorExpenseVisibility:
    def test_operator_sees_only_own_expenses(
        self, client, db, admin_user,
        active_site, supplier, category,
    ):
        """Operator gets only expenses where created_by == current_user.id."""
        op1 = _make_operator(db, "Op A", "opa@test.example.com")
        op2 = _make_operator(db, "Op B", "opb@test.example.com")
        # Only op1 has an active assignment
        _assign(db, active_site, op1, admin_user, active=True)
        _assign(db, active_site, op2, admin_user, active=False)  # ended

        exp_own = _make_expense(db, number="HIST-O-001", site=active_site,
                                 supplier=supplier, category=category,
                                 created_by=op1, amount=Decimal("100.00"))
        exp_other = _make_expense(db, number="HIST-O-002", site=active_site,
                                   supplier=supplier, category=category,
                                   created_by=op2, amount=Decimal("200.00"))

        token_op1 = _token(op1)
        r = _get_expenses(client, token_op1, active_site.id)
        assert r.status_code == 200, r.text
        ids = {item["id"] for item in r.json()["items"]}
        assert exp_own.id in ids
        assert exp_other.id not in ids
        assert r.json()["total"] == 1

    def test_operator_items_have_no_payment_fields(
        self, client, db, admin_user,
        active_site, supplier, category,
    ):
        """Operator response items must NOT contain total_paid / outstanding / payment_status."""
        op = _make_operator(db, "Op NoPay", "opnopay@test.example.com")
        _assign(db, active_site, op, admin_user, active=True)
        _make_expense(db, number="HIST-O-003", site=active_site,
                      supplier=supplier, category=category,
                      created_by=op, amount=Decimal("300.00"))

        token = _token(op)
        r = _get_expenses(client, token, active_site.id)
        assert r.status_code == 200, r.text
        item = r.json()["items"][0]
        assert "total_paid" not in item
        assert "outstanding" not in item
        assert "payment_status" not in item

    def test_operator_cannot_see_unassigned_site_expenses(
        self, client, db, admin_user, site_type,
        supplier, category,
    ):
        """Operator gets 403 for a site they are not assigned to."""
        other_site = Site(name="Other", site_code="OTH-HIST-01",
                          site_type_id=site_type.id, is_active=True)
        db.add(other_site)
        db.flush()

        op = _make_operator(db, "Op Unassigned", "op_unassigned@test.example.com")
        # no assignment to other_site

        r = _get_expenses(client, _token(op), other_site.id)
        assert r.status_code == 403


# ─────────────────────────────────────────────────────────────────────────────
# Expense filters
# ─────────────────────────────────────────────────────────────────────────────

class TestExpenseFilters:
    def test_filter_by_date_from_and_date_to(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category,
    ):
        op = _make_operator(db, "Op Dates", "op_dates@test.example.com")
        old = _make_expense(db, number="HIST-F-001", site=active_site,
                             supplier=supplier, category=category,
                             created_by=op, amount=Decimal("100.00"),
                             created_at=datetime(2024, 1, 15, tzinfo=timezone.utc))
        new = _make_expense(db, number="HIST-F-002", site=active_site,
                             supplier=supplier, category=category,
                             created_by=op, amount=Decimal("200.00"),
                             created_at=datetime(2024, 7, 15, tzinfo=timezone.utc))

        r = _get_expenses(client, admin_token, active_site.id,
                          date_from="2024-06-01", date_to="2024-12-31")
        assert r.status_code == 200
        ids = {i["id"] for i in r.json()["items"]}
        assert new.id in ids
        assert old.id not in ids

        r2 = _get_expenses(client, admin_token, active_site.id,
                           date_from="2024-01-01", date_to="2024-03-31")
        ids2 = {i["id"] for i in r2.json()["items"]}
        assert old.id in ids2
        assert new.id not in ids2

    def test_filter_by_supplier_id(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category,
    ):
        op = _make_operator(db, "Op Sup", "op_sup@test.example.com")
        sup2 = Supplier(name="Supplier B")
        db.add(sup2)
        db.flush()

        exp_a = _make_expense(db, number="HIST-F-003", site=active_site,
                               supplier=supplier, category=category, created_by=op)
        exp_b = _make_expense(db, number="HIST-F-004", site=active_site,
                               supplier=sup2, category=category, created_by=op)

        r = _get_expenses(client, admin_token, active_site.id, supplier_id=supplier.id)
        assert r.status_code == 200
        ids = {i["id"] for i in r.json()["items"]}
        assert exp_a.id in ids
        assert exp_b.id not in ids

    def test_filter_by_category_id(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category,
    ):
        from app.models import ExpenseCategory
        op = _make_operator(db, "Op Cat", "op_cat@test.example.com")
        cat2 = ExpenseCategory(name="Category B")
        db.add(cat2)
        db.flush()

        exp_a = _make_expense(db, number="HIST-F-005", site=active_site,
                               supplier=supplier, category=category, created_by=op)
        exp_b = _make_expense(db, number="HIST-F-006", site=active_site,
                               supplier=supplier, category=cat2, created_by=op)

        r = _get_expenses(client, admin_token, active_site.id, category_id=category.id)
        assert r.status_code == 200
        ids = {i["id"] for i in r.json()["items"]}
        assert exp_a.id in ids
        assert exp_b.id not in ids

    def test_filter_by_approval_status(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category,
    ):
        op = _make_operator(db, "Op Status", "op_status@test.example.com")
        draft = _make_expense(db, number="HIST-F-007", site=active_site,
                               supplier=supplier, category=category,
                               created_by=op, status=ApprovalStatus.DRAFT)
        submitted = _make_expense(db, number="HIST-F-008", site=active_site,
                                   supplier=supplier, category=category,
                                   created_by=op, status=ApprovalStatus.SUBMITTED)

        r = _get_expenses(client, admin_token, active_site.id,
                          approval_status="DRAFT")
        assert r.status_code == 200
        ids = {i["id"] for i in r.json()["items"]}
        assert draft.id in ids
        assert submitted.id not in ids

    def test_invalid_approval_status_returns_400(
        self, client, admin_token, active_site,
    ):
        r = _get_expenses(client, admin_token, active_site.id, approval_status="BOGUS")
        assert r.status_code == 400

    def test_operator_filters_apply_within_own_scope(
        self, client, db, admin_user,
        active_site, supplier, category,
    ):
        """Filters AND operator scope restrict together."""
        from app.models import ExpenseCategory
        op = _make_operator(db, "Op FltScope", "op_flt_scope@test.example.com")
        op2 = _make_operator(db, "Op FltScope2", "op_flt_scope2@test.example.com")
        _assign(db, active_site, op, admin_user, active=True)

        cat_a = category
        cat_b = ExpenseCategory(name="Cat B for scope filter")
        db.add(cat_b)
        db.flush()

        own_a = _make_expense(db, number="HIST-F-009", site=active_site,
                               supplier=supplier, category=cat_a, created_by=op)
        _make_expense(db, number="HIST-F-010", site=active_site,
                      supplier=supplier, category=cat_b, created_by=op)
        # Other operator's expense with cat_a — must NOT appear
        _make_expense(db, number="HIST-F-011", site=active_site,
                      supplier=supplier, category=cat_a, created_by=op2)

        r = _get_expenses(client, _token(op), active_site.id, category_id=cat_a.id)
        assert r.status_code == 200
        ids = {i["id"] for i in r.json()["items"]}
        assert own_a.id in ids
        assert r.json()["total"] == 1


# ─────────────────────────────────────────────────────────────────────────────
# Pagination shape
# ─────────────────────────────────────────────────────────────────────────────

class TestExpensePagination:
    def test_pagination_shape(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category,
    ):
        op = _make_operator(db, "Op PagShape", "op_pag@test.example.com")
        for i in range(12):
            _make_expense(db, number=f"HIST-PG-{i:03d}", site=active_site,
                          supplier=supplier, category=category, created_by=op)

        r = client.get(
            f"/api/v1/sites/{active_site.id}/expenses",
            params={"page": 1, "page_size": 5},
            headers=hdr(admin_token),
        )
        assert r.status_code == 200
        body = r.json()
        assert set(body.keys()) >= {"items", "total", "page", "page_size", "total_pages"}
        assert body["total"] == 12
        assert body["page"] == 1
        assert body["page_size"] == 5
        assert body["total_pages"] == 3
        assert len(body["items"]) == 5

    def test_pagination_no_duplicates_across_pages(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category,
    ):
        op = _make_operator(db, "Op PagDups", "op_pag2@test.example.com")
        for i in range(7):
            _make_expense(db, number=f"HIST-PGD-{i:03d}", site=active_site,
                          supplier=supplier, category=category, created_by=op)

        collected = []
        for page in (1, 2):
            r = client.get(
                f"/api/v1/sites/{active_site.id}/expenses",
                params={"page": page, "page_size": 4},
                headers=hdr(admin_token),
            )
            assert r.status_code == 200
            collected.extend(i["id"] for i in r.json()["items"])
        assert len(collected) == 7
        assert len(set(collected)) == len(collected), "Duplicate IDs across pages"

    def test_page_past_end_is_empty(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category,
    ):
        op = _make_operator(db, "Op PagEnd", "op_pag3@test.example.com")
        _make_expense(db, number="HIST-PGE-001", site=active_site,
                      supplier=supplier, category=category, created_by=op)

        r = client.get(
            f"/api/v1/sites/{active_site.id}/expenses",
            params={"page": 99, "page_size": 10},
            headers=hdr(admin_token),
        )
        assert r.status_code == 200
        body = r.json()
        assert body["items"] == []
        assert body["total"] == 1
        assert body["total_pages"] == 1


# ─────────────────────────────────────────────────────────────────────────────
# Sorting
# ─────────────────────────────────────────────────────────────────────────────

class TestExpenseSorting:
    def test_admin_can_sort_by_total_amount(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category,
    ):
        op = _make_operator(db, "Op SortAmt", "op_sort_amt@test.example.com")
        small = _make_expense(db, number="HIST-SA-001", site=active_site,
                               supplier=supplier, category=category,
                               created_by=op, amount=Decimal("100.00"))
        big = _make_expense(db, number="HIST-SA-002", site=active_site,
                             supplier=supplier, category=category,
                             created_by=op, amount=Decimal("9000.00"))

        r = client.get(
            f"/api/v1/sites/{active_site.id}/expenses",
            params={"sort": "total_amount", "order": "desc"},
            headers=hdr(admin_token),
        )
        assert r.status_code == 200
        ids = [i["id"] for i in r.json()["items"]]
        assert ids.index(big.id) < ids.index(small.id)

    def test_operator_cannot_sort_by_total_amount(
        self, client, db, admin_user,
        active_site, supplier, category,
    ):
        """total_amount sort alias is admin-only; operators must get 400."""
        op = _make_operator(db, "Op SortDeny", "op_sort_deny@test.example.com")
        _assign(db, active_site, op, admin_user, active=True)
        _make_expense(db, number="HIST-SD-001", site=active_site,
                      supplier=supplier, category=category, created_by=op)

        r = client.get(
            f"/api/v1/sites/{active_site.id}/expenses",
            params={"sort": "total_amount"},
            headers=hdr(_token(op)),
        )
        assert r.status_code == 400
        assert "not sortable" in r.json()["detail"]

    def test_sort_by_created_at_desc(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category,
    ):
        op = _make_operator(db, "Op SortDate", "op_sort_date@test.example.com")
        older = _make_expense(db, number="HIST-SC-001", site=active_site,
                               supplier=supplier, category=category,
                               created_by=op,
                               created_at=datetime(2024, 1, 1, tzinfo=timezone.utc))
        newer = _make_expense(db, number="HIST-SC-002", site=active_site,
                               supplier=supplier, category=category,
                               created_by=op,
                               created_at=datetime(2024, 9, 1, tzinfo=timezone.utc))

        r = client.get(
            f"/api/v1/sites/{active_site.id}/expenses",
            params={"sort": "created_at", "order": "desc"},
            headers=hdr(admin_token),
        )
        assert r.status_code == 200
        ids = [i["id"] for i in r.json()["items"]]
        assert ids.index(newer.id) < ids.index(older.id)


# ─────────────────────────────────────────────────────────────────────────────
# Auth / access
# ─────────────────────────────────────────────────────────────────────────────

class TestExpenseAuth:
    def test_unauthenticated_401(self, client, active_site):
        r = client.get(f"/api/v1/sites/{active_site.id}/expenses")
        assert r.status_code == 401

    def test_unknown_site_404_for_admin(self, client, admin_token):
        r = _get_expenses(client, admin_token, 999999)
        assert r.status_code == 404


# ─────────────────────────────────────────────────────────────────────────────
# Activity timeline
# ─────────────────────────────────────────────────────────────────────────────

class TestActivityTimeline:
    def test_operator_forbidden_on_activity(
        self, client, db, admin_user,
        active_site, operator_user,
    ):
        """Activity endpoint is admin-only; operators must receive 403."""
        _assign(db, active_site, operator_user, admin_user, active=True)
        r = _get_activity(client, _token(operator_user), active_site.id)
        assert r.status_code == 403

    def test_unauthenticated_401(self, client, active_site):
        r = client.get(f"/api/v1/sites/{active_site.id}/activity")
        assert r.status_code == 401

    def test_unknown_site_404(self, client, admin_token):
        r = _get_activity(client, admin_token, 999999)
        assert r.status_code == 404

    def test_activity_timeline_has_events_from_assignment(
        self, client, db, admin_user, admin_token,
        active_site, operator_user,
    ):
        """An assignment creates at least one ASSIGNMENT_STARTED event."""
        _assign(db, active_site, operator_user, admin_user, active=True)

        r = _get_activity(client, admin_token, active_site.id)
        assert r.status_code == 200, r.text
        body = r.json()
        event_types = {e["event_type"] for e in body["items"]}
        assert "ASSIGNMENT_STARTED" in event_types

    def test_activity_timeline_has_approval_event(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category, operator_user,
    ):
        """Approving an expense creates an EXPENSE_APPROVED event in the timeline."""
        op = operator_user
        exp = _make_expense(db, number="HIST-ACT-001", site=active_site,
                             supplier=supplier, category=category,
                             created_by=op, status=ApprovalStatus.APPROVED)
        db.add(ExpenseApprovalEvent(
            expense_id=exp.id,
            admin_id=admin_user.id,
            decision=ApprovalDecision.APPROVED,
        ))
        db.flush()

        r = _get_activity(client, admin_token, active_site.id)
        assert r.status_code == 200, r.text
        types = {e["event_type"] for e in r.json()["items"]}
        assert "EXPENSE_APPROVED" in types

    def test_activity_timeline_item_shape(
        self, client, db, admin_user, admin_token,
        active_site, operator_user,
    ):
        """Every timeline item must carry the required fields."""
        _assign(db, active_site, operator_user, admin_user, active=True)

        r = _get_activity(client, admin_token, active_site.id)
        assert r.status_code == 200, r.text
        items = r.json()["items"]
        assert len(items) > 0, "Expected at least one timeline event"
        for item in items:
            assert "event_time" in item
            assert "event_type" in item
            assert "actor_description" in item
            assert "entity_type" in item
            assert "description" in item
            assert "source" in item

    def test_activity_pagination_shape(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category, operator_user,
    ):
        """Pagination envelope is correct on the activity endpoint."""
        # Create several expenses + approval events to build up events
        for i in range(5):
            exp = _make_expense(
                db, number=f"HIST-ACT-PAG-{i:03d}", site=active_site,
                supplier=supplier, category=category,
                created_by=operator_user, status=ApprovalStatus.APPROVED,
            )
            db.add(ExpenseApprovalEvent(
                expense_id=exp.id,
                admin_id=admin_user.id,
                decision=ApprovalDecision.APPROVED,
            ))
        db.flush()

        r = client.get(
            f"/api/v1/sites/{active_site.id}/activity",
            params={"page": 1, "page_size": 3},
            headers=hdr(admin_token),
        )
        assert r.status_code == 200, r.text
        body = r.json()
        assert set(body.keys()) >= {"items", "total", "page", "page_size", "total_pages"}
        assert body["page"] == 1
        assert body["page_size"] == 3
        assert len(body["items"]) <= 3
        assert body["total"] >= 5
        assert body["total_pages"] >= 2

    def test_activity_sorted_newest_first(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category, operator_user,
    ):
        """Timeline events must be sorted newest-first."""
        # Two approval events for different expenses
        for i in range(2):
            exp = _make_expense(
                db, number=f"HIST-ACT-ORD-{i:03d}", site=active_site,
                supplier=supplier, category=category,
                created_by=operator_user, status=ApprovalStatus.APPROVED,
            )
            db.add(ExpenseApprovalEvent(
                expense_id=exp.id,
                admin_id=admin_user.id,
                decision=ApprovalDecision.APPROVED,
            ))
        db.flush()

        r = _get_activity(client, admin_token, active_site.id)
        assert r.status_code == 200, r.text
        times = [e["event_time"] for e in r.json()["items"]]
        assert times == sorted(times, reverse=True), "Events not sorted newest-first"

    def test_activity_scoped_to_site(
        self, client, db, admin_user, admin_token,
        active_site, supplier, category, site_type,
    ):
        """Activity endpoint returns only events for the requested site."""
        other_site = Site(name="Other Site Hist", site_code="HIST-OTH-02",
                          site_type_id=site_type.id, is_active=True)
        db.add(other_site)
        db.flush()

        op = _make_operator(db, "Op ScopeAct", "op_scope_act@test.example.com")
        _assign(db, other_site, op, admin_user, active=True)

        # Only expense on other_site
        exp = _make_expense(db, number="HIST-ACT-SC-001", site=other_site,
                             supplier=supplier, category=category,
                             created_by=op, status=ApprovalStatus.APPROVED)
        db.add(ExpenseApprovalEvent(
            expense_id=exp.id,
            admin_id=admin_user.id,
            decision=ApprovalDecision.APPROVED,
        ))
        db.flush()

        # active_site has nothing — its activity should be empty
        r = _get_activity(client, admin_token, active_site.id)
        assert r.status_code == 200, r.text
        # None of the other_site expense events should appear
        entity_ids = {e.get("entity_id") for e in r.json()["items"]}
        assert exp.id not in entity_ids
