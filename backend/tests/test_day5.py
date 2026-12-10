"""
Day 5 tests: submission, approvals, payments, dashboards, data security.
"""
from decimal import Decimal
from datetime import date

from app.models import (
    ExpenseApprovalEvent,
    Payment,
    SiteAssignment,
    ApprovalStatus,
    ApprovalDecision,
    PaymentMode,
)


def hdr(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ═══════════════════════════════════════════════════════════════════════════════
# A. EXPENSE SUBMISSION
# ═══════════════════════════════════════════════════════════════════════════════

class TestExpenseSubmission:
    def test_operator_submits_draft(
        self, client, operator_token, draft_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{draft_expense.id}/submit",
            headers=hdr(operator_token),
        )
        assert resp.status_code == 200
        assert resp.json()["approval_status"] == "SUBMITTED"

    def test_submit_sets_submitted_at(
        self, client, operator_token, draft_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{draft_expense.id}/submit",
            headers=hdr(operator_token),
        )
        assert resp.status_code == 200
        assert resp.json()["submitted_at"] is not None

    def test_submit_returned_expense(
        self, client, db, operator_token, draft_expense
    ):
        draft_expense.approval_status = ApprovalStatus.RETURNED
        db.flush()
        resp = client.post(
            f"/api/v1/expenses/{draft_expense.id}/submit",
            headers=hdr(operator_token),
        )
        assert resp.status_code == 200
        assert resp.json()["approval_status"] == "SUBMITTED"

    def test_submit_already_submitted_rejected(
        self, client, operator_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/submit",
            headers=hdr(operator_token),
        )
        assert resp.status_code == 400

    def test_submit_approved_expense_rejected(
        self, client, operator_token, approved_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/submit",
            headers=hdr(operator_token),
        )
        assert resp.status_code == 400

    def test_other_operator_cannot_submit(
        self, client, second_operator_token, draft_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{draft_expense.id}/submit",
            headers=hdr(second_operator_token),
        )
        assert resp.status_code == 403

    def test_submit_requires_active_assignment(
        self, client, db, operator_token, draft_expense, operator_user
    ):
        # End the active assignment
        assignment = (
            db.query(SiteAssignment)
            .filter(
                SiteAssignment.site_id == draft_expense.site_id,
                SiteAssignment.operator_id == operator_user.id,
                SiteAssignment.is_active.is_(True),
            )
            .first()
        )
        if assignment:
            from datetime import datetime, timezone
            assignment.is_active = False
            assignment.ended_at = datetime.now(timezone.utc)
            db.flush()

        resp = client.post(
            f"/api/v1/expenses/{draft_expense.id}/submit",
            headers=hdr(operator_token),
        )
        assert resp.status_code == 403

    def test_submit_response_has_no_payment_fields(
        self, client, operator_token, draft_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{draft_expense.id}/submit",
            headers=hdr(operator_token),
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "total_paid" not in body
        assert "outstanding" not in body
        assert "payment_status" not in body


# ═══════════════════════════════════════════════════════════════════════════════
# B. PENDING APPROVAL QUEUE
# ═══════════════════════════════════════════════════════════════════════════════

class TestPendingQueue:
    def test_admin_sees_submitted_expenses(
        self, client, admin_token, submitted_expense
    ):
        resp = client.get("/api/v1/expenses/pending", headers=hdr(admin_token))
        assert resp.status_code == 200
        ids = [e["id"] for e in resp.json()["items"]]
        assert submitted_expense.id in ids

    def test_pending_excludes_draft(
        self, client, admin_token, draft_expense
    ):
        _ = draft_expense
        resp = client.get("/api/v1/expenses/pending", headers=hdr(admin_token))
        assert resp.status_code == 200
        ids = [e["id"] for e in resp.json()["items"]]
        assert draft_expense.id not in ids

    def test_pending_excludes_approved(
        self, client, admin_token, approved_expense
    ):
        resp = client.get("/api/v1/expenses/pending", headers=hdr(admin_token))
        assert resp.status_code == 200
        ids = [e["id"] for e in resp.json()["items"]]
        assert approved_expense.id not in ids

    def test_operator_cannot_access_pending(
        self, client, operator_token
    ):
        resp = client.get("/api/v1/expenses/pending", headers=hdr(operator_token))
        assert resp.status_code == 403

    def test_pending_includes_payment_fields_for_admin(
        self, client, admin_token, submitted_expense
    ):
        resp = client.get("/api/v1/expenses/pending", headers=hdr(admin_token))
        assert resp.status_code == 200
        items = [e for e in resp.json()["items"] if e["id"] == submitted_expense.id]
        assert len(items) == 1
        body = items[0]
        assert "total_paid" in body
        assert "outstanding" in body
        assert "payment_status" in body


# ═══════════════════════════════════════════════════════════════════════════════
# C. APPROVAL DECISIONS
# ═══════════════════════════════════════════════════════════════════════════════

class TestApproveExpense:
    def test_admin_approves_submitted(
        self, client, admin_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        assert resp.json()["approval_status"] == "APPROVED"

    def test_approve_creates_approval_event(
        self, client, db, admin_token, submitted_expense
    ):
        client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={},
            headers=hdr(admin_token),
        )
        event = (
            db.query(ExpenseApprovalEvent)
            .filter(ExpenseApprovalEvent.expense_id == submitted_expense.id)
            .first()
        )
        assert event is not None
        assert event.decision == ApprovalDecision.APPROVED

    def test_approve_draft_rejected(
        self, client, admin_token, draft_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{draft_expense.id}/approve",
            json={},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400

    def test_approve_already_approved_rejected(
        self, client, admin_token, approved_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/approve",
            json={},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400

    def test_operator_cannot_approve(
        self, client, operator_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={},
            headers=hdr(operator_token),
        )
        assert resp.status_code == 403

    def test_approve_response_includes_payment_fields(
        self, client, admin_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "total_paid" in body
        assert "outstanding" in body
        assert "payment_status" in body
        assert body["payment_status"] == "NOT_PAID"


class TestReturnExpense:
    def test_admin_returns_with_reason(
        self, client, admin_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/return",
            json={"reason": "Invoice missing"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        assert resp.json()["approval_status"] == "RETURNED"

    def test_return_creates_event_with_reason(
        self, client, db, admin_token, submitted_expense
    ):
        client.post(
            f"/api/v1/expenses/{submitted_expense.id}/return",
            json={"reason": "Need more details"},
            headers=hdr(admin_token),
        )
        event = (
            db.query(ExpenseApprovalEvent)
            .filter(ExpenseApprovalEvent.expense_id == submitted_expense.id)
            .first()
        )
        assert event.decision == ApprovalDecision.RETURNED
        assert event.reason == "Need more details"

    def test_return_without_reason_rejected(
        self, client, admin_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/return",
            json={"reason": ""},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 422

    def test_return_blank_reason_rejected(
        self, client, admin_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/return",
            json={"reason": "   "},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 422

    def test_return_draft_rejected(
        self, client, admin_token, draft_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{draft_expense.id}/return",
            json={"reason": "Bad"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400

    def test_operator_cannot_return(
        self, client, operator_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/return",
            json={"reason": "Bad"},
            headers=hdr(operator_token),
        )
        assert resp.status_code == 403

    def test_returned_expense_can_be_resubmitted(
        self, client, db, operator_token, admin_token, submitted_expense
    ):
        _ = db
        # Admin returns it
        client.post(
            f"/api/v1/expenses/{submitted_expense.id}/return",
            json={"reason": "Fix items"},
            headers=hdr(admin_token),
        )
        # Operator resubmits
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/submit",
            headers=hdr(operator_token),
        )
        assert resp.status_code == 200
        assert resp.json()["approval_status"] == "SUBMITTED"


class TestRejectExpense:
    def test_admin_rejects_with_reason(
        self, client, admin_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/reject",
            json={"reason": "Duplicate submission"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        assert resp.json()["approval_status"] == "REJECTED"

    def test_reject_creates_event(
        self, client, db, admin_token, submitted_expense
    ):
        _ = db
        client.post(
            f"/api/v1/expenses/{submitted_expense.id}/reject",
            json={"reason": "Fraud"},
            headers=hdr(admin_token),
        )
        event = (
            db.query(ExpenseApprovalEvent)
            .filter(ExpenseApprovalEvent.expense_id == submitted_expense.id)
            .first()
        )
        assert event.decision == ApprovalDecision.REJECTED
        assert event.reason == "Fraud"

    def test_reject_without_reason_rejected(
        self, client, admin_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/reject",
            json={"reason": ""},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 422

    def test_operator_cannot_reject(
        self, client, operator_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/reject",
            json={"reason": "Bad"},
            headers=hdr(operator_token),
        )
        assert resp.status_code == 403

    def test_reject_draft_rejected(
        self, client, admin_token, draft_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{draft_expense.id}/reject",
            json={"reason": "Bad"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400


class TestApprovalHistory:
    def test_admin_gets_approval_history(
        self, client, db, admin_token, approved_expense
    ):
        _ = db
        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}/approval-history",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        assert len(resp.json()) >= 1

    def test_history_preserves_all_events(
        self, client, db, admin_token, operator_token, submitted_expense
    ):
        _ = db
        # Return then resubmit then approve — 2 events total
        client.post(
            f"/api/v1/expenses/{submitted_expense.id}/return",
            json={"reason": "Fix it"},
            headers=hdr(admin_token),
        )
        client.post(
            f"/api/v1/expenses/{submitted_expense.id}/submit",
            headers=hdr(operator_token),
        )
        client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={},
            headers=hdr(admin_token),
        )
        resp = client.get(
            f"/api/v1/expenses/{submitted_expense.id}/approval-history",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        assert len(resp.json()) == 2

    def test_operator_cannot_access_approval_history(
        self, client, operator_token, approved_expense
    ):
        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}/approval-history",
            headers=hdr(operator_token),
        )
        assert resp.status_code == 403


# ═══════════════════════════════════════════════════════════════════════════════
# D. OPTIONAL INITIAL PAYMENT DURING APPROVAL
# ═══════════════════════════════════════════════════════════════════════════════

class TestInitialPaymentDuringApproval:
    def test_approve_without_payment_is_not_paid(
        self, client, admin_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        assert resp.json()["payment_status"] == "NOT_PAID"
        assert Decimal(resp.json()["total_paid"]) == Decimal("0.00")

    def test_approve_with_partial_initial_payment(
        self, client, db, admin_token, submitted_expense
    ):
        _ = db
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={
                "initial_payment": {
                    "amount": "500.00",
                    "payment_method": "CASH",
                }
            },
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["payment_status"] == "PARTIALLY_PAID"
        assert Decimal(body["total_paid"]) == Decimal("500.00")
        assert Decimal(body["outstanding"]) == Decimal("1500.00")

    def test_approve_with_full_initial_payment(
        self, client, db, admin_token, submitted_expense
    ):
        _ = db
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={
                "initial_payment": {
                    "amount": "2000.00",
                    "payment_method": "BANK_TRANSFER",
                }
            },
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        assert resp.json()["payment_status"] == "PAID"

    def test_initial_payment_creates_payment_record(
        self, client, db, admin_token, submitted_expense
    ):
        client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={
                "initial_payment": {
                    "amount": "1000.00",
                    "payment_method": "CHEQUE",
                    "reference_number": "CHQ-001",
                }
            },
            headers=hdr(admin_token),
        )
        payment = (
            db.query(Payment)
            .filter(Payment.expense_id == submitted_expense.id)
            .first()
        )
        assert payment is not None
        assert Decimal(str(payment.amount)) == Decimal("1000.00")
        assert payment.payment_mode == PaymentMode.CHEQUE
        assert payment.reference_number == "CHQ-001"

    def test_initial_payment_exceeding_total_rejected(
        self, client, admin_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={
                "initial_payment": {
                    "amount": "9999.00",
                    "payment_method": "CASH",
                }
            },
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400

    def test_initial_payment_zero_rejected(
        self, client, admin_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={
                "initial_payment": {
                    "amount": "0.00",
                    "payment_method": "CASH",
                }
            },
            headers=hdr(admin_token),
        )
        assert resp.status_code == 422

    def test_initial_payment_invalid_method_rejected(
        self, client, admin_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={
                "initial_payment": {
                    "amount": "100.00",
                    "payment_method": "BITCOIN",
                }
            },
            headers=hdr(admin_token),
        )
        assert resp.status_code == 422


# ═══════════════════════════════════════════════════════════════════════════════
# E. MANUAL PAYMENT APIs
# ═══════════════════════════════════════════════════════════════════════════════

class TestManualPayments:
    def test_admin_records_partial_payment(
        self, client, admin_token, approved_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "1000.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert Decimal(body["amount"]) == Decimal("1000.00")
        assert body["payment_mode"] == "CASH"

    def test_admin_records_multiple_partial_payments(
        self, client, admin_token, approved_expense
    ):
        client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "2000.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "2000.00", "payment_method": "BANK_TRANSFER"},
            headers=hdr(admin_token),
        )
        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        assert len(resp.json()) == 2

    def test_exact_full_payment(
        self, client, admin_token, approved_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "5000.00", "payment_method": "BANK_TRANSFER"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 201

    def test_overpayment_rejected(
        self, client, admin_token, approved_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "9999.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400

    def test_zero_payment_rejected(
        self, client, admin_token, approved_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "0.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 422

    def test_negative_payment_rejected(
        self, client, admin_token, approved_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "-100.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 422

    def test_payment_on_unapproved_expense_rejected(
        self, client, admin_token, submitted_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/payments",
            json={"amount": "100.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400

    def test_payment_on_rejected_expense_rejected(
        self, client, db, admin_token, submitted_expense
    ):
        submitted_expense.approval_status = ApprovalStatus.REJECTED
        db.flush()
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/payments",
            json={"amount": "100.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400

    def test_operator_cannot_record_payment(
        self, client, operator_token, approved_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "100.00", "payment_method": "CASH"},
            headers=hdr(operator_token),
        )
        assert resp.status_code == 403

    def test_operator_cannot_list_payments(
        self, client, operator_token, approved_expense
    ):
        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            headers=hdr(operator_token),
        )
        assert resp.status_code == 403

    def test_payment_history_preserved(
        self, client, db, admin_token, approved_expense
    ):
        _ = db
        client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "1000.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "1000.00", "payment_method": "UPI"},
            headers=hdr(admin_token),
        )
        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            headers=hdr(admin_token),
        )
        assert len(resp.json()) == 2
        modes = {p["payment_mode"] for p in resp.json()}
        assert "CASH" in modes
        assert "UPI" in modes

    def test_second_payment_respects_outstanding(
        self, client, admin_token, approved_expense
    ):
        # Pay 4000 of 5000
        client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "4000.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        # Try to pay 2000 — only 1000 outstanding
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "2000.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400

    def test_payment_with_reference_and_notes(
        self, client, admin_token, approved_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={
                "amount": "500.00",
                "payment_method": "BANK_TRANSFER",
                "reference_number": "TXN-12345",
                "notes": "First instalment",
                "payment_date": str(date.today()),
            },
            headers=hdr(admin_token),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["reference_number"] == "TXN-12345"
        assert body["remarks"] == "First instalment"


# ═══════════════════════════════════════════════════════════════════════════════
# F. PAYMENT STATUS CALCULATION
# ═══════════════════════════════════════════════════════════════════════════════

class TestPaymentStatusCalculation:
    def test_not_paid_when_no_payments(
        self, client, admin_token, approved_expense
    ):
        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        assert resp.json()["payment_status"] == "NOT_PAID"
        assert Decimal(resp.json()["total_paid"]) == Decimal("0.00")

    def test_partially_paid_after_partial_payment(
        self, client, admin_token, approved_expense
    ):
        client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "2500.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}",
            headers=hdr(admin_token),
        )
        assert resp.json()["payment_status"] == "PARTIALLY_PAID"
        assert Decimal(resp.json()["outstanding"]) == Decimal("2500.00")

    def test_paid_after_full_payment(
        self, client, admin_token, approved_expense
    ):
        client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "5000.00", "payment_method": "BANK_TRANSFER"},
            headers=hdr(admin_token),
        )
        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}",
            headers=hdr(admin_token),
        )
        assert resp.json()["payment_status"] == "PAID"
        assert Decimal(resp.json()["outstanding"]) == Decimal("0.00")

    def test_paid_after_multiple_partial_payments(
        self, client, admin_token, approved_expense
    ):
        for _ in range(5):
            client.post(
                f"/api/v1/expenses/{approved_expense.id}/payments",
                json={"amount": "1000.00", "payment_method": "CASH"},
                headers=hdr(admin_token),
            )
        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}",
            headers=hdr(admin_token),
        )
        assert resp.json()["payment_status"] == "PAID"


# ═══════════════════════════════════════════════════════════════════════════════
# G. DATA SECURITY — OPERATOR CANNOT SEE PAYMENT FIELDS
# ═══════════════════════════════════════════════════════════════════════════════

class TestOperatorPaymentFieldLeakage:
    def test_operator_expense_list_has_no_payment_fields(
        self, client, operator_token, draft_expense
    ):
        _ = draft_expense
        resp = client.get("/api/v1/expenses", headers=hdr(operator_token))
        assert resp.status_code == 200
        for exp in resp.json():
            assert "total_paid" not in exp
            assert "outstanding" not in exp
            assert "payment_status" not in exp

    def test_operator_expense_detail_has_no_payment_fields(
        self, client, operator_token, draft_expense
    ):
        _ = draft_expense
        resp = client.get(
            f"/api/v1/expenses/{draft_expense.id}",
            headers=hdr(operator_token),
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "total_paid" not in body
        assert "outstanding" not in body
        assert "payment_status" not in body

    def test_admin_expense_detail_has_payment_fields(
        self, client, admin_token, approved_expense
    ):
        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "total_paid" in body
        assert "outstanding" in body
        assert "payment_status" in body

    def test_no_password_hash_in_expense_response(
        self, client, admin_token, approved_expense
    ):
        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}",
            headers=hdr(admin_token),
        )
        assert "password" not in str(resp.json())

    def test_no_storage_filename_in_expense_response(
        self, client, operator_token, draft_expense
    ):
        resp = client.get(
            f"/api/v1/expenses/{draft_expense.id}",
            headers=hdr(operator_token),
        )
        assert "storage_filename" not in str(resp.json())


# ═══════════════════════════════════════════════════════════════════════════════
# H. DASHBOARDS
# ═══════════════════════════════════════════════════════════════════════════════

class TestAdminDashboard:
    def test_admin_dashboard_returns_200(
        self, client, admin_token
    ):
        resp = client.get("/api/v1/dashboard/admin", headers=hdr(admin_token))
        assert resp.status_code == 200

    def test_admin_dashboard_fields_present(
        self, client, admin_token
    ):
        resp = client.get("/api/v1/dashboard/admin", headers=hdr(admin_token))
        body = resp.json()
        assert "total_sites" in body
        assert "active_sites" in body
        assert "total_expenses" in body
        assert "pending_approval" in body
        assert "approved_total" in body
        assert "total_paid" in body
        assert "total_outstanding" in body

    def test_admin_dashboard_counts_submitted(
        self, client, admin_token, submitted_expense
    ):
        _ = submitted_expense
        resp = client.get("/api/v1/dashboard/admin", headers=hdr(admin_token))
        assert resp.json()["pending_approval"] >= 1

    def test_operator_cannot_access_admin_dashboard(
        self, client, operator_token
    ):
        resp = client.get("/api/v1/dashboard/admin", headers=hdr(operator_token))
        assert resp.status_code == 403

    def test_admin_dashboard_has_no_payment_references_for_operator(
        self, client, admin_token
    ):
        # Admin dashboard is fine to have financial data
        resp = client.get("/api/v1/dashboard/admin", headers=hdr(admin_token))
        assert resp.status_code == 200
        # Verify it's numeric, not leaking raw payment records
        body = resp.json()
        assert isinstance(body["total_paid"], (int, float, str))


class TestOperatorDashboard:
    def test_operator_dashboard_returns_200(
        self, client, operator_token
    ):
        resp = client.get("/api/v1/dashboard/operator", headers=hdr(operator_token))
        assert resp.status_code == 200

    def test_operator_dashboard_fields_present(
        self, client, operator_token
    ):
        resp = client.get("/api/v1/dashboard/operator", headers=hdr(operator_token))
        body = resp.json()
        assert "assigned_sites" in body
        assert "draft_expenses" in body
        assert "submitted_expenses" in body
        assert "returned_expenses" in body
        assert "approved_expenses" in body

    def test_operator_dashboard_has_no_financial_fields(
        self, client, operator_token
    ):
        resp = client.get("/api/v1/dashboard/operator", headers=hdr(operator_token))
        body = resp.json()
        assert "total_paid" not in body
        assert "outstanding" not in body
        assert "approved_total" not in body
        assert "payment_status" not in body

    def test_operator_dashboard_counts_own_expenses(
        self, client, operator_token, draft_expense
    ):
        _ = draft_expense
        resp = client.get("/api/v1/dashboard/operator", headers=hdr(operator_token))
        assert resp.json()["draft_expenses"] >= 1

    def test_admin_cannot_access_operator_dashboard(
        self, client, admin_token
    ):
        resp = client.get("/api/v1/dashboard/operator", headers=hdr(admin_token))
        assert resp.status_code == 403

    def test_operator_dashboard_counts_assigned_sites(
        self, client, operator_token, active_assignment
    ):
        _ = active_assignment
        resp = client.get("/api/v1/dashboard/operator", headers=hdr(operator_token))
        assert resp.json()["assigned_sites"] >= 1
