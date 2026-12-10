"""
Site deactivation lifecycle tests (task 2.2).

Covers `app/services/lifecycle.py::deactivate_site` via the
`PATCH /api/v1/sites/{site_id}/deactivate` endpoint:
- active assignments ended (is_active False, ended_at set)
- historical expenses / payments / approvals / attachments /
  assignment rows preserved
- audit row created (SITE_DEACTIVATED)
- notification rows created for affected operators
- 404 for a missing site
- idempotency: deactivating an already-inactive site returns 400

Uses the PostgreSQL test-DB conventions from tests/conftest.py
(per-test rollback isolation, TestClient bound to the same session).
"""
from datetime import date, datetime, timezone
from decimal import Decimal

from app.models import (
    ApprovalDecision,
    ApprovalStatus,
    Attachment,
    AuditLog,
    Expense,
    ExpenseApprovalEvent,
    Notification,
    Payment,
    PaymentMode,
    Site,
    SiteAssignment,
)

DEACTIVATE = "/api/v1/sites/{site_id}/deactivate"


# ── Helpers ──────────────────────────────────────────────────────────────────

def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _make_expense(db, site, supplier, category, operator, admin, *, number, status_):
    expense = Expense(
        site_id=site.id,
        supplier_id=supplier.id,
        category_id=category.id,
        created_by=operator.id,
        expense_number=number,
        subtotal=Decimal("1000.00"),
        total_amount=Decimal("1000.00"),
        approval_status=status_,
        submitted_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )
    db.add(expense)
    db.flush()
    db.add(
        ExpenseApprovalEvent(
            expense_id=expense.id,
            admin_id=admin.id,
            decision=ApprovalDecision.APPROVED,
        )
    )
    db.flush()
    payment = Payment(
        expense_id=expense.id,
        recorded_by=admin.id,
        amount=Decimal("400.00"),
        payment_date=date(2024, 1, 5),
        payment_mode=PaymentMode.BANK_TRANSFER,
    )
    db.add(payment)
    db.flush()
    attachment = Attachment(
        expense_id=expense.id,
        uploaded_by=operator.id,
        original_filename="invoice.pdf",
        storage_filename=f"uuid-{number}",
        mime_type="application/pdf",
    )
    db.add(attachment)
    db.flush()
    return expense, payment, attachment


# ── Tests ───────────────────────────────────────────────────────────────────

def test_deactivate_ends_active_assignments(client, db, admin_token, active_site, operator_user, admin_user):
    assignment = SiteAssignment(
        site_id=active_site.id,
        operator_id=operator_user.id,
        assigned_by=admin_user.id,
        is_active=True,
    )
    db.add(assignment)
    db.flush()
    assert assignment.ended_at is None

    resp = client.patch(DEACTIVATE.format(site_id=active_site.id), headers=_auth(admin_token))
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == active_site.id
    assert body["is_active"] is False

    db.refresh(assignment)
    assert assignment.is_active is False
    assert assignment.ended_at is not None
    assert assignment.ended_at.tzinfo is not None  # aware UTC timestamp


def test_deactivate_preserves_history(
    client, db, admin_token, active_site, operator_user, admin_user,
    supplier, category,
):
    assignment = SiteAssignment(
        site_id=active_site.id,
        operator_id=operator_user.id,
        assigned_by=admin_user.id,
        is_active=True,
    )
    db.add(assignment)
    db.flush()

    expense, payment, _ = _make_expense(
        db, active_site, supplier, category, operator_user, admin_user,
        number="EXP-DEACT-01", status_=ApprovalStatus.APPROVED,
    )
    attachment = db.query(Attachment).filter_by(expense_id=expense.id).one()

    resp = client.patch(DEACTIVATE.format(site_id=active_site.id), headers=_auth(admin_token))
    assert resp.status_code == 200

    # Site inactive, assignment ended but still present
    site = db.get(Site, active_site.id)
    assert site.is_active is False
    rows = db.query(SiteAssignment).filter_by(site_id=active_site.id).all()
    assert len(rows) == 1
    assert rows[0].is_active is False
    assert rows[0].ended_at is not None

    # Expense, payment, approval event, attachment all preserved
    db.expire_all()
    kept_expense = db.get(Expense, expense.id)
    assert kept_expense is not None
    assert kept_expense.approval_status == ApprovalStatus.APPROVED
    kept_payment = db.get(Payment, payment.id)
    assert kept_payment is not None
    assert kept_payment.amount == Decimal("400.00")
    events = db.query(ExpenseApprovalEvent).filter_by(expense_id=expense.id).all()
    assert len(events) == 1
    kept_attachment = db.get(Attachment, attachment.id)
    assert kept_attachment is not None


def test_deactivate_creates_audit_and_notifications(
    client, db, admin_token, active_site, operator_user, second_operator, admin_user,
):
    assignment = SiteAssignment(
        site_id=active_site.id,
        operator_id=operator_user.id,
        assigned_by=admin_user.id,
        is_active=True,
    )
    db.add(assignment)
    db.flush()
    assignment_id = assignment.id

    resp = client.patch(DEACTIVATE.format(site_id=active_site.id), headers=_auth(admin_token))
    assert resp.status_code == 200

    db.expire_all()

    audit = (
        db.query(AuditLog)
        .filter_by(action="SITE_DEACTIVATED", entity_type="site", entity_id=active_site.id)
        .all()
    )
    assert len(audit) == 1
    entry = audit[0]
    assert entry.actor_user_id == admin_user.id
    assert active_site.name in entry.description
    meta = entry.metadata_json or {}
    assert meta.get("site_code") == active_site.site_code
    assert meta.get("ended_assignment_ids") == [assignment_id]

    notifications = (
        db.query(Notification)
        .filter_by(
            event_type="SITE_DEACTIVATED",
            recipient_user_id=operator_user.id,
            entity_type="site",
            entity_id=active_site.id,
        )
        .all()
    )
    assert len(notifications) == 1
    assert active_site.name in notifications[0].title

    # Unaffected operator receives nothing
    other = (
        db.query(Notification)
        .filter_by(recipient_user_id=second_operator.id)
        .all()
    )
    assert other == []


def test_deactivate_missing_site_404(client, db, admin_token):
    _ = db
    resp = client.patch(DEACTIVATE.format(site_id=999999), headers=_auth(admin_token))
    assert resp.status_code == 404
    assert resp.json()["detail"] == "Site not found"


def test_deactivate_already_inactive_400(client, db, admin_token, inactive_site):
    resp = client.patch(DEACTIVATE.format(site_id=inactive_site.id), headers=_auth(admin_token))
    assert resp.status_code == 400
    assert "already inactive" in resp.json()["detail"]

    # No audit row was written for the rejected (idempotent) call
    audit = (
        db.query(AuditLog)
        .filter_by(action="SITE_DEACTIVATED", entity_id=inactive_site.id)
        .all()
    )
    assert audit == []


def test_deactivate_requires_admin(client, db, operator_token, active_site):
    resp = client.patch(DEACTIVATE.format(site_id=active_site.id), headers=_auth(operator_token))
    assert resp.status_code == 403

    site = db.get(Site, active_site.id)
    assert site.is_active is True  # unchanged
