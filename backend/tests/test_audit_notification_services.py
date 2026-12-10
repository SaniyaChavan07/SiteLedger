"""
Unit tests for the audit and notification services (task 2.1).

Uses the shared PostgreSQL test-DB session (`db` fixture) with the
savepoint/rollback isolation from conftest — no commits to real data.
"""
from decimal import Decimal

from sqlalchemy import select

import app.services.audit_service as audit_service
import app.services.notification_service as notification_service
from app.core.security import hash_password
from app.models import AuditLog, Notification, User, UserRole


# ── audit_service ─────────────────────────────────────────────────────────────

class TestAuditLog:
    def test_log_adds_row_without_commit(self, db, admin_user):
        entry = audit_service.log(
            db,
            actor_user_id=admin_user.id,
            action=audit_service.SITE_CREATED,
            entity_type="site",
            entity_id=123,
            description="Site created",
            metadata={"site_name": "Tower A", "site_code": "TWR-001"},
        )
        assert entry.id is not None  # flushed, not committed
        stored = db.get(AuditLog, entry.id)
        assert stored is not None
        assert stored.action == "SITE_CREATED"
        assert stored.entity_type == "site"
        assert stored.entity_id == 123
        assert stored.metadata_json == {"site_name": "Tower A", "site_code": "TWR-001"}
        assert stored.actor_user_id == admin_user.id

    def test_log_strips_sensitive_metadata(self, db, admin_user):
        entry = audit_service.log(
            db,
            actor_user_id=admin_user.id,
            action=audit_service.USER_CREATED,
            entity_type="user",
            entity_id=5,
            description="User created",
            metadata={
                "email": "op@x.com",
                "role": "SITE_OPERATOR",
                "password": "Admin@123",
                "password_hash": "pbkdf2...",
                "token": "abc",
                "api_key": "k1",
                "invoice_bytes": b"\x00\x01",
                "card_number": "4111111111111111",
            },
        )
        meta = entry.metadata_json
        assert meta is not None
        assert "password" not in meta
        assert "password_hash" not in meta
        assert "token" not in meta
        assert "api_key" not in meta
        assert "invoice_bytes" not in meta
        assert "card_number" not in meta
        assert meta["email"] == "op@x.com"
        assert meta["role"] == "SITE_OPERATOR"

    def test_log_keeps_safe_values_only(self, db, admin_user):
        entry = audit_service.log(
            db,
            actor_user_id=admin_user.id,
            action=audit_service.EXPENSE_UPDATED,
            entity_type="expense",
            entity_id=9,
            description="Updated",
            metadata={
                "site_id": 3,
                "status": "SUBMITTED",
                "amount": Decimal("150.00"),
                "names": ["a", "b"],
                "object": {"nested": "dropped"},  # non-representable → dropped
            },
        )
        meta = entry.metadata_json
        assert meta == {
            "site_id": 3,
            "status": "SUBMITTED",
            "amount": "150.00",
            "names": ["a", "b"],
        }

    def test_log_all_sensitive_metadata_yields_none(self, db, admin_user):
        entry = audit_service.log(
            db,
            actor_user_id=admin_user.id,
            action=audit_service.PAYMENT_RECORDED,
            entity_type="payment",
            entity_id=1,
            description="Payment recorded",
            metadata={"secret": "s", "token": "t"},
        )
        assert entry.metadata_json is None

    def test_description_truncated_to_500(self, db, admin_user):
        entry = audit_service.log(
            db,
            actor_user_id=admin_user.id,
            action=audit_service.BUDGET_UPDATED,
            entity_type="budget",
            entity_id=1,
            description="x" * 800,
        )
        assert len(entry.description) == 500

    def test_log_many(self, db, admin_user):
        entries = audit_service.log_many(
            db,
            [
                dict(
                    actor_user_id=admin_user.id,
                    action=audit_service.SITE_CREATED,
                    entity_type="site",
                    entity_id=1,
                    description="s1",
                ),
                dict(
                    actor_user_id=admin_user.id,
                    action=audit_service.SITE_UPDATED,
                    entity_type="site",
                    entity_id=1,
                    description="s2",
                    metadata={"status": "ACTIVE"},
                ),
            ],
        )
        assert len(entries) == 2
        assert [e.action for e in entries] == ["SITE_CREATED", "SITE_UPDATED"]
        assert all(e.id is not None for e in entries)

    def test_action_constants_exist(self):
        for name in (
            "USER_CREATED", "USER_DEACTIVATED", "USER_REACTIVATED",
            "SITE_CREATED", "SITE_UPDATED", "SITE_DEACTIVATED",
            "OPERATOR_ASSIGNED", "ASSIGNMENT_ENDED",
            "SUPPLIER_CREATED", "SUPPLIER_UPDATED",
            "CATEGORY_CREATED", "CATEGORY_UPDATED", "CATEGORY_DELETED",
            "BUDGET_CREATED", "BUDGET_UPDATED",
            "EXPENSE_CREATED", "EXPENSE_UPDATED", "INVOICE_UPLOADED",
            "EXPENSE_SUBMITTED", "EXPENSE_RETURNED", "EXPENSE_APPROVED",
            "EXPENSE_REJECTED", "EXPENSE_RESUBMITTED",
            "PAYMENT_RECORDED",
        ):
            assert isinstance(getattr(audit_service, name), str)


# ── notification_service ──────────────────────────────────────────────────────

class TestNotify:
    def test_notify_creates_rows_without_commit(self, db, admin_user, operator_user):
        rows = notification_service.notify(
            db,
            recipient_user_ids=[admin_user.id, operator_user.id],
            event_type=notification_service.EXPENSE_SUBMITTED,
            title="Expense submitted",
            message="EXP-1 was submitted for approval.",
            entity_type="expense",
            entity_id=7,
        )
        assert len(rows) == 2
        assert all(r.id is not None for r in rows)
        for r in rows:
            assert r.event_type == "EXPENSE_SUBMITTED"
            assert r.read_at is None
            assert r.entity_type == "expense"
            assert r.entity_id == 7

    def test_notify_dedupes_recipients(self, db, operator_user):
        rows = notification_service.notify(
            db,
            recipient_user_ids=[operator_user.id, operator_user.id, operator_user.id],
            event_type=notification_service.SITE_ASSIGNED,
            title="Assigned",
            message="You were assigned to a site.",
        )
        assert len(rows) == 1
        assert rows[0].entity_type is None and rows[0].entity_id is None

    def test_notify_empty_recipients_noop(self, db):
        rows = notification_service.notify(
            db,
            recipient_user_ids=[],
            event_type=notification_service.ASSIGNMENT_ENDED,
            title="Ended",
            message="Assignment ended.",
        )
        assert rows == []
        count = db.execute(select(Notification)).scalars().all()
        assert count == []

    def test_notify_admins_targets_active_admins_only(self, db, admin_user, operator_user):
        # An inactive admin must be skipped.
        inactive_admin = User(
            full_name="Sleeping Admin",
            email="sleepy@test.example.com",
            password_hash=hash_password("Sleepy@123"),
            role=UserRole.ADMIN,
            is_active=False,
        )
        db.add(inactive_admin)
        db.flush()

        rows = notification_service.notify_admins(
            db,
            event_type=notification_service.USER_DEACTIVATED,
            title="User deactivated",
            message="An operator was deactivated.",
            entity_type="user",
            entity_id=operator_user.id,
        )
        recipients = {r.recipient_user_id for r in rows}
        assert recipients == {admin_user.id}
        for r in rows:
            assert r.event_type == "USER_DEACTIVATED"

    def test_notify_operator_payment_generic_message(self, db, operator_user):
        row = notification_service.notify_operator_payment_generic(
            db,
            operator_user_id=operator_user.id,
            expense_id=42,
            expense_number="EXP-0042",
        )
        assert row.message == "A payment update was recorded for your expense."
        assert row.event_type == "PAYMENT_RECORDED"
        assert row.recipient_user_id == operator_user.id
        assert row.entity_type == "expense"
        assert row.entity_id == 42
        # No payment detail fields exist on the row by construction.
        assert row.title == "Payment update for EXP-0042"
        text = row.message + row.title
        for banned in ("amount", "₹", "UPI", "NEFT", "reference", "paid", "balance"):
            assert banned.lower() not in text.lower()

    def test_event_type_constants_exist(self):
        for name in (
            "EXPENSE_SUBMITTED", "EXPENSE_RESUBMITTED",
            "SITE_ASSIGNED", "ASSIGNMENT_ENDED", "SITE_DEACTIVATED",
            "EXPENSE_APPROVED", "EXPENSE_RETURNED", "EXPENSE_REJECTED",
            "PAYMENT_RECORDED", "USER_DEACTIVATED",
        ):
            assert isinstance(getattr(notification_service, name), str)
