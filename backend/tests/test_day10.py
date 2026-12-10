"""
Day 10 tests: payment management, overpayment protection, operator data-leakage,
the full 80000-scenario described in the brief, and existing workflow regression.
"""
from decimal import Decimal
from datetime import date

import pytest

from app.models import (
    Expense,
    SiteAssignment,
    ApprovalStatus,
)


def hdr(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ═══════════════════════════════════════════════════════════════════════════════
# A.  FULL 80 000 PAYMENT SCENARIO
#     Approved = 80 000
#     Payment 1 = 20 000  → PARTIALLY_PAID, outstanding = 60 000
#     Payment 2 = 30 000  → PARTIALLY_PAID, outstanding = 30 000
#     Payment 3 = 30 000  → PAID, outstanding = 0
#     Extra 1 000         → rejected (400), records unchanged
# ═══════════════════════════════════════════════════════════════════════════════

@pytest.fixture()
def expense_80k(db, active_site, supplier, category, operator_user, admin_user) -> Expense:
    """An APPROVED expense with total_amount = 80 000.00"""
    from decimal import Decimal
    from datetime import datetime, timezone
    from app.models import ExpenseItem, ExpenseApprovalEvent, ApprovalDecision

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
        expense_number="EXP-80K-01",
        subtotal=Decimal("80000.00"),
        additional_charges=Decimal("0.00"),
        total_amount=Decimal("80000.00"),
        approval_status=ApprovalStatus.APPROVED,
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(exp)
    db.flush()

    db.add(ExpenseItem(
        expense_id=exp.id,
        item_name="Structural Steel",
        unit="MT",
        quantity=Decimal("1.000"),
        unit_price=Decimal("80000.00"),
        line_total=Decimal("80000.00"),
    ))
    db.add(ExpenseApprovalEvent(
        expense_id=exp.id,
        admin_id=admin_user.id,
        decision=ApprovalDecision.APPROVED,
    ))
    db.flush()
    return exp


class TestFull80kScenario:
    def test_initial_state_not_paid(self, client, admin_token, expense_80k):
        resp = client.get(f"/api/v1/expenses/{expense_80k.id}", headers=hdr(admin_token))
        assert resp.status_code == 200
        body = resp.json()
        assert body["payment_status"] == "NOT_PAID"
        assert Decimal(body["total_paid"]) == Decimal("0.00")
        assert Decimal(body["outstanding"]) == Decimal("80000.00")

    def test_payment1_20k_partially_paid(self, client, admin_token, expense_80k):
        r = client.post(
            f"/api/v1/expenses/{expense_80k.id}/payments",
            json={"amount": "20000.00", "payment_method": "BANK_TRANSFER"},
            headers=hdr(admin_token),
        )
        assert r.status_code == 201

        resp = client.get(f"/api/v1/expenses/{expense_80k.id}", headers=hdr(admin_token))
        body = resp.json()
        assert body["payment_status"] == "PARTIALLY_PAID"
        assert Decimal(body["total_paid"]) == Decimal("20000.00")
        assert Decimal(body["outstanding"]) == Decimal("60000.00")

    def test_payment2_30k_still_partially_paid(self, client, admin_token, expense_80k):
        client.post(
            f"/api/v1/expenses/{expense_80k.id}/payments",
            json={"amount": "20000.00", "payment_method": "BANK_TRANSFER"},
            headers=hdr(admin_token),
        )
        client.post(
            f"/api/v1/expenses/{expense_80k.id}/payments",
            json={"amount": "30000.00", "payment_method": "CHEQUE"},
            headers=hdr(admin_token),
        )

        resp = client.get(f"/api/v1/expenses/{expense_80k.id}", headers=hdr(admin_token))
        body = resp.json()
        assert body["payment_status"] == "PARTIALLY_PAID"
        assert Decimal(body["total_paid"]) == Decimal("50000.00")
        assert Decimal(body["outstanding"]) == Decimal("30000.00")

    def test_payment3_30k_fully_paid(self, client, admin_token, expense_80k):
        for amount in ["20000.00", "30000.00", "30000.00"]:
            client.post(
                f"/api/v1/expenses/{expense_80k.id}/payments",
                json={"amount": amount, "payment_method": "BANK_TRANSFER"},
                headers=hdr(admin_token),
            )

        resp = client.get(f"/api/v1/expenses/{expense_80k.id}", headers=hdr(admin_token))
        body = resp.json()
        assert body["payment_status"] == "PAID"
        assert Decimal(body["total_paid"]) == Decimal("80000.00")
        assert Decimal(body["outstanding"]) == Decimal("0.00")

    def test_extra_1000_after_full_payment_rejected(self, client, admin_token, expense_80k):
        # Pay off the full amount
        for amount in ["20000.00", "30000.00", "30000.00"]:
            client.post(
                f"/api/v1/expenses/{expense_80k.id}/payments",
                json={"amount": amount, "payment_method": "BANK_TRANSFER"},
                headers=hdr(admin_token),
            )

        # Try an extra 1000 — must be rejected
        over = client.post(
            f"/api/v1/expenses/{expense_80k.id}/payments",
            json={"amount": "1000.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert over.status_code == 400

        # Existing records must be unchanged
        payments_resp = client.get(
            f"/api/v1/expenses/{expense_80k.id}/payments",
            headers=hdr(admin_token),
        )
        assert len(payments_resp.json()) == 3

        # Status must still be PAID
        resp = client.get(f"/api/v1/expenses/{expense_80k.id}", headers=hdr(admin_token))
        assert resp.json()["payment_status"] == "PAID"


# ═══════════════════════════════════════════════════════════════════════════════
# B.  PAYMENT FORM VALIDATION
# ═══════════════════════════════════════════════════════════════════════════════

class TestPaymentValidation:
    def test_zero_amount_rejected(self, client, admin_token, approved_expense):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "0.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 422

    def test_negative_amount_rejected(self, client, admin_token, approved_expense):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "-1.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 422

    def test_overpayment_rejected_with_message(self, client, admin_token, approved_expense):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "99999.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400
        assert "outstanding" in resp.json()["detail"].lower() or "exceed" in resp.json()["detail"].lower()

    def test_invalid_payment_method_rejected(self, client, admin_token, approved_expense):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "100.00", "payment_method": "WIRE"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 422

    def test_all_valid_payment_methods_accepted(self, client, admin_token, approved_expense):
        for method in ["CASH", "BANK_TRANSFER", "CHEQUE", "UPI", "OTHER"]:
            resp = client.post(
                f"/api/v1/expenses/{approved_expense.id}/payments",
                json={"amount": "100.00", "payment_method": method},
                headers=hdr(admin_token),
            )
            assert resp.status_code == 201, f"Method {method} should be accepted"

    def test_payment_date_defaults_to_today(self, client, admin_token, approved_expense):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "100.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 201
        assert resp.json()["payment_date"] == str(date.today())

    def test_payment_date_can_be_set(self, client, admin_token, approved_expense):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "100.00", "payment_method": "CASH", "payment_date": "2026-01-15"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 201
        assert resp.json()["payment_date"] == "2026-01-15"

    def test_reference_and_notes_stored(self, client, admin_token, approved_expense):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={
                "amount": "500.00",
                "payment_method": "BANK_TRANSFER",
                "reference_number": "TXN-99999",
                "notes": "Third instalment",
            },
            headers=hdr(admin_token),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["reference_number"] == "TXN-99999"
        assert body["remarks"] == "Third instalment"  # notes → remarks in response

    def test_response_has_payment_mode_not_payment_method(self, client, admin_token, approved_expense):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "100.00", "payment_method": "UPI"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert "payment_mode" in body
        assert body["payment_mode"] == "UPI"
        assert "payment_method" not in body


# ═══════════════════════════════════════════════════════════════════════════════
# C.  PAYMENT API AUTHORIZATION
# ═══════════════════════════════════════════════════════════════════════════════

class TestPaymentAuthorization:
    def test_operator_cannot_record_payment(self, client, operator_token, approved_expense):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "100.00", "payment_method": "CASH"},
            headers=hdr(operator_token),
        )
        assert resp.status_code == 403

    def test_operator_cannot_list_payments(self, client, operator_token, approved_expense):
        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            headers=hdr(operator_token),
        )
        assert resp.status_code == 403

    def test_unauthenticated_cannot_record_payment(self, client, approved_expense):
        resp = client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "100.00", "payment_method": "CASH"},
        )
        # HTTPBearer returns 403 when no credentials are provided (FastAPI default)
        assert resp.status_code in (401, 403)

    def test_unauthenticated_cannot_list_payments(self, client, approved_expense):
        resp = client.get(f"/api/v1/expenses/{approved_expense.id}/payments")
        assert resp.status_code in (401, 403)

    def test_payment_on_draft_rejected(self, client, admin_token, draft_expense):
        resp = client.post(
            f"/api/v1/expenses/{draft_expense.id}/payments",
            json={"amount": "100.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400

    def test_payment_on_submitted_rejected(self, client, admin_token, submitted_expense):
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/payments",
            json={"amount": "100.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400

    def test_payment_on_returned_rejected(self, client, db, admin_token, submitted_expense, operator_token):
        _ = (db, operator_token)
        # Return the expense
        client.post(
            f"/api/v1/expenses/{submitted_expense.id}/return",
            json={"reason": "Needs correction"},
            headers=hdr(admin_token),
        )
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/payments",
            json={"amount": "100.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400

    def test_payment_on_rejected_expense_rejected(self, client, db, admin_token, submitted_expense):
        _ = db
        client.post(
            f"/api/v1/expenses/{submitted_expense.id}/reject",
            json={"reason": "Duplicate"},
            headers=hdr(admin_token),
        )
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/payments",
            json={"amount": "100.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400


# ═══════════════════════════════════════════════════════════════════════════════
# D.  OPERATOR DATA LEAKAGE — payment fields must NOT appear in operator responses
# ═══════════════════════════════════════════════════════════════════════════════

class TestOperatorPaymentDataLeakage:
    def test_operator_list_expenses_has_no_payment_fields(
        self, client, operator_token, draft_expense
    ):
        _ = draft_expense
        resp = client.get("/api/v1/expenses", headers=hdr(operator_token))
        assert resp.status_code == 200
        for exp in resp.json():
            assert "total_paid" not in exp
            assert "outstanding" not in exp
            assert "payment_status" not in exp

    def test_operator_detail_has_no_payment_fields(
        self, client, operator_token, draft_expense
    ):
        resp = client.get(
            f"/api/v1/expenses/{draft_expense.id}",
            headers=hdr(operator_token),
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "total_paid" not in body
        assert "outstanding" not in body
        assert "payment_status" not in body

    def test_operator_cannot_see_payment_references(
        self, client, operator_token, draft_expense
    ):
        resp = client.get(
            f"/api/v1/expenses/{draft_expense.id}",
            headers=hdr(operator_token),
        )
        assert "reference_number" not in str(resp.json())
        assert "payment_mode" not in str(resp.json())

    def test_admin_expense_detail_has_payment_fields(
        self, client, admin_token, approved_expense
    ):
        # First record a payment so the fields are non-trivial
        client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "1000.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        body = resp.json()
        assert "total_paid" in body
        assert "outstanding" in body
        assert "payment_status" in body
        assert Decimal(body["total_paid"]) == Decimal("1000.00")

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
# E.  PAYMENT HISTORY PRESERVATION
# ═══════════════════════════════════════════════════════════════════════════════

class TestPaymentHistoryPreservation:
    def test_multiple_payments_all_preserved(self, client, admin_token, approved_expense):
        for i, method in enumerate(["CASH", "UPI", "CHEQUE"]):
            client.post(
                f"/api/v1/expenses/{approved_expense.id}/payments",
                json={
                    "amount": "1000.00",
                    "payment_method": method,
                    "reference_number": f"REF-{i:03d}",
                },
                headers=hdr(admin_token),
            )

        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        body = resp.json()
        assert len(body) == 3
        modes = {p["payment_mode"] for p in body}
        assert modes == {"CASH", "UPI", "CHEQUE"}
        refs = {p["reference_number"] for p in body}
        assert "REF-000" in refs
        assert "REF-001" in refs
        assert "REF-002" in refs

    def test_failed_overpayment_does_not_alter_history(self, client, admin_token, approved_expense):
        client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "1000.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        # Attempt overpayment
        client.post(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            json={"amount": "99999.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        resp = client.get(
            f"/api/v1/expenses/{approved_expense.id}/payments",
            headers=hdr(admin_token),
        )
        assert len(resp.json()) == 1  # only the successful payment remains


# ═══════════════════════════════════════════════════════════════════════════════
# F.  INITIAL PAYMENT AT APPROVAL — no duplicate records
# ═══════════════════════════════════════════════════════════════════════════════

class TestInitialPaymentNoDuplicates:
    def test_approve_with_initial_payment_creates_exactly_one_record(
        self, client, db, admin_token, submitted_expense
    ):
        _ = db
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={
                "initial_payment": {
                    "amount": "500.00",
                    "payment_method": "CASH",
                    "reference_number": "INIT-001",
                }
            },
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200

        payments = client.get(
            f"/api/v1/expenses/{submitted_expense.id}/payments",
            headers=hdr(admin_token),
        )
        assert len(payments.json()) == 1
        assert Decimal(payments.json()[0]["amount"]) == Decimal("500.00")

    def test_approve_without_payment_creates_no_payment_record(
        self, client, db, admin_token, submitted_expense
    ):
        _ = db
        client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={},
            headers=hdr(admin_token),
        )
        payments = client.get(
            f"/api/v1/expenses/{submitted_expense.id}/payments",
            headers=hdr(admin_token),
        )
        assert len(payments.json()) == 0


# ═══════════════════════════════════════════════════════════════════════════════
# G.  HEALTH ENDPOINTS
# ═══════════════════════════════════════════════════════════════════════════════

class TestHealthEndpoints:
    def test_health_ok(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

    def test_database_health_ok(self, client):
        resp = client.get("/health/database")
        assert resp.status_code == 200
        assert resp.json()["database"] == "connected"


# ═══════════════════════════════════════════════════════════════════════════════
# H.  AUTHENTICATION REGRESSION
# ═══════════════════════════════════════════════════════════════════════════════

class TestAuthRegression:
    def test_login_valid_credentials(self, client, admin_user):
        resp = client.post("/api/v1/auth/login", json={
            "email": admin_user.email,
            "password": "Admin@123",
        })
        assert resp.status_code == 200
        assert "access_token" in resp.json()

    def test_login_wrong_password(self, client, admin_user):
        resp = client.post("/api/v1/auth/login", json={
            "email": admin_user.email,
            "password": "WrongPass!",
        })
        assert resp.status_code == 401

    def test_inactive_user_blocked(self, client, inactive_user):
        resp = client.post("/api/v1/auth/login", json={
            "email": inactive_user.email,
            "password": "Inactive@123",
        })
        assert resp.status_code == 401

    def test_no_token_returns_401_or_403(self, client):
        # FastAPI's HTTPBearer returns 403 when no credentials provided
        resp = client.get("/api/v1/expenses")
        assert resp.status_code in (401, 403)


# ═══════════════════════════════════════════════════════════════════════════════
# I.  EXPENSE WORKFLOW REGRESSION
# ═══════════════════════════════════════════════════════════════════════════════

class TestExpenseWorkflowRegression:
    def test_full_workflow_draft_to_paid(
        self, client, db, admin_token, operator_token,
        active_site, supplier, category, active_assignment
    ):
        _ = (db, active_assignment)
        # 1. Operator creates draft
        create = client.post("/api/v1/expenses", json={
            "site_id": active_site.id,
            "supplier_id": supplier.id,
            "category_id": category.id,
            "additional_charges": "0.00",
            "items": [
                {"item_name": "Paint", "unit": "Ltrs",
                 "quantity": "10.000", "unit_price": "150.00"},
            ],
        }, headers=hdr(operator_token))
        assert create.status_code == 201
        exp_id = create.json()["id"]

        # 2. Operator submits
        submit = client.post(f"/api/v1/expenses/{exp_id}/submit", headers=hdr(operator_token))
        assert submit.status_code == 200
        assert submit.json()["approval_status"] == "SUBMITTED"

        # 3. Admin approves
        approve = client.post(f"/api/v1/expenses/{exp_id}/approve", json={}, headers=hdr(admin_token))
        assert approve.status_code == 200
        assert approve.json()["approval_status"] == "APPROVED"
        total = Decimal(approve.json()["total_amount"])

        # 4. Admin records payment
        pay = client.post(f"/api/v1/expenses/{exp_id}/payments",
                          json={"amount": str(total), "payment_method": "BANK_TRANSFER"},
                          headers=hdr(admin_token))
        assert pay.status_code == 201

        # 5. Status is PAID
        final = client.get(f"/api/v1/expenses/{exp_id}", headers=hdr(admin_token))
        assert final.json()["payment_status"] == "PAID"

    def test_return_edit_resubmit_workflow(
        self, client, db, admin_token, operator_token, submitted_expense
    ):
        _ = db
        # Admin returns
        ret = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/return",
            json={"reason": "Missing invoice number"},
            headers=hdr(admin_token),
        )
        assert ret.status_code == 200
        assert ret.json()["approval_status"] == "RETURNED"

        # Operator edits
        edit = client.patch(
            f"/api/v1/expenses/{submitted_expense.id}",
            json={"supplier_invoice_number": "INV-2026-001"},
            headers=hdr(operator_token),
        )
        assert edit.status_code == 200

        # Operator resubmits
        resub = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/submit",
            headers=hdr(operator_token),
        )
        assert resub.status_code == 200
        assert resub.json()["approval_status"] == "SUBMITTED"

        # Admin approves the second time
        approve = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/approve",
            json={},
            headers=hdr(admin_token),
        )
        assert approve.status_code == 200
        assert approve.json()["approval_status"] == "APPROVED"

    def test_rejected_expense_cannot_receive_payment(
        self, client, db, admin_token, submitted_expense
    ):
        _ = db
        # Reject
        client.post(
            f"/api/v1/expenses/{submitted_expense.id}/reject",
            json={"reason": "Duplicate"},
            headers=hdr(admin_token),
        )
        # Attempt payment
        resp = client.post(
            f"/api/v1/expenses/{submitted_expense.id}/payments",
            json={"amount": "100.00", "payment_method": "CASH"},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400
