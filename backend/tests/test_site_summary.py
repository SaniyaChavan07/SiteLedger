"""
Task 3.3 — GET /api/v1/sites/{site_id}/summary (admin only).

Covers:
- Exact status counts and aggregated amounts (PostgreSQL aggregation).
- Per-supplier totals including paid / outstanding from Payment records.
- 403 for site operators (financial figures are admin-only).
- 404 for a missing site.
"""
from datetime import date
from decimal import Decimal

from app.models import (
    ApprovalStatus,
    Expense,
    Payment,
    PaymentMode,
    Supplier,
)


def hdr(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def D(v) -> Decimal:
    """Parse a JSON-serialized money value (string or number) into Decimal."""
    return Decimal(str(v))


def make_expense(db, *, number, site, supplier, category, operator, amount, status):
    exp = Expense(
        site_id=site.id,
        supplier_id=supplier.id,
        category_id=category.id,
        created_by=operator.id,
        expense_number=number,
        subtotal=amount,
        additional_charges=Decimal("0.00"),
        total_amount=amount,
        approval_status=status,
    )
    db.add(exp)
    db.flush()
    return exp


def make_payment(db, *, expense, admin, amount):
    p = Payment(
        expense_id=expense.id,
        recorded_by=admin.id,
        amount=amount,
        payment_date=date(2024, 1, 15),
        payment_mode=PaymentMode.BANK_TRANSFER,
    )
    db.add(p)
    db.flush()
    return p


class TestSiteSummary:
    def test_summary_counts_and_amounts(
        self, client, db, admin_user, admin_token, operator_user,
        active_site, supplier, category,
    ):
        # ── seed ──────────────────────────────────────────────────────────
        supplier_b = Supplier(name="Second Supplier Ltd")
        db.add(supplier_b)
        db.flush()

        approved_big = make_expense(
            db, number="SUM-AP-1", site=active_site, supplier=supplier,
            category=category, operator=operator_user,
            amount=Decimal("5000.00"), status=ApprovalStatus.APPROVED,
        )
        make_expense(
            db, number="SUM-AP-2", site=active_site, supplier=supplier_b,
            category=category, operator=operator_user,
            amount=Decimal("1500.00"), status=ApprovalStatus.APPROVED,
        )
        make_expense(
            db, number="SUM-SB-1", site=active_site, supplier=supplier,
            category=category, operator=operator_user,
            amount=Decimal("2000.00"), status=ApprovalStatus.SUBMITTED,
        )
        make_expense(
            db, number="SUM-RJ-1", site=active_site, supplier=supplier,
            category=category, operator=operator_user,
            amount=Decimal("300.00"), status=ApprovalStatus.REJECTED,
        )
        make_expense(
            db, number="SUM-RT-1", site=active_site, supplier=supplier,
            category=category, operator=operator_user,
            amount=Decimal("400.00"), status=ApprovalStatus.RETURNED,
        )
        make_expense(
            db, number="SUM-DR-1", site=active_site, supplier=supplier_b,
            category=category, operator=operator_user,
            amount=Decimal("100.00"), status=ApprovalStatus.DRAFT,
        )
        make_expense(
            db, number="SUM-DR-2", site=active_site, supplier=supplier_b,
            category=category, operator=operator_user,
            amount=Decimal("900.00"), status=ApprovalStatus.DRAFT,
        )

        # Payments only against the big approved expense: 2000 + 500 = 2500
        make_payment(db, expense=approved_big, admin=admin_user, amount=Decimal("2000.00"))
        make_payment(db, expense=approved_big, admin=admin_user, amount=Decimal("500.00"))
        db.flush()

        # ── call ───────────────────────────────────────────────────────────
        resp = client.get(
            f"/api/v1/sites/{active_site.id}/summary",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200, resp.text
        body = resp.json()

        assert body["site_id"] == active_site.id
        assert body["site_name"] == active_site.name
        assert body["site_code"] == active_site.site_code

        assert body["total_expense_count"] == 7
        assert D(body["total_expense_amount"]) == Decimal("10200.00")

        assert body["approved_count"] == 2
        assert D(body["approved_total"]) == Decimal("6500.00")
        assert body["pending_count"] == 1
        assert body["rejected_count"] == 1
        assert body["returned_count"] == 1
        assert body["draft_count"] == 2

        # approval_history_counts mirrors the top-level breakdown
        ah = body["approval_history_counts"]
        assert ah["total_expense_count"] == 7
        assert ah["approved_count"] == 2
        assert D(ah["approved_total"]) == Decimal("6500.00")
        assert ah["pending_count"] == 1
        assert ah["rejected_count"] == 1
        assert ah["returned_count"] == 1
        assert ah["draft_count"] == 2

        # ── supplier summary ──────────────────────────────────────────────
        ss = body["supplier_summary"]
        assert len(ss) == 2
        # Ordered by total_amount desc: supplier (7700) then supplier_b (2500)
        a, b = ss
        assert a["supplier_id"] == supplier.id
        assert a["supplier_name"] == supplier.name
        assert a["expense_count"] == 4
        assert D(a["total_amount"]) == Decimal("7700.00")
        assert D(a["paid_total"]) == Decimal("2500.00")
        assert D(a["outstanding_total"]) == Decimal("5200.00")

        assert b["supplier_id"] == supplier_b.id
        assert b["expense_count"] == 3
        assert D(b["total_amount"]) == Decimal("2500.00")
        assert D(b["paid_total"]) == Decimal("0.00")
        assert D(b["outstanding_total"]) == Decimal("2500.00")

    def test_summary_empty_site(
        self, client, admin_token, active_site,
    ):
        resp = client.get(
            f"/api/v1/sites/{active_site.id}/summary",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["total_expense_count"] == 0
        assert D(body["total_expense_amount"]) == Decimal("0.00")
        assert body["supplier_summary"] == []

    def test_summary_forbidden_for_operator(
        self, client, operator_token, active_site,
    ):
        resp = client.get(
            f"/api/v1/sites/{active_site.id}/summary",
            headers=hdr(operator_token),
        )
        assert resp.status_code == 403

    def test_summary_unauthenticated(
        self, client, active_site,
    ):
        resp = client.get(f"/api/v1/sites/{active_site.id}/summary")
        assert resp.status_code == 401

    def test_summary_missing_site_404(
        self, client, admin_token,
    ):
        resp = client.get(
            "/api/v1/sites/999999/summary",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 404
