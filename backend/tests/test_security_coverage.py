# pyright: reportUnusedVariable=false
"""
Task 2.4 — security coverage sweep for deactivation rules.

Existing coverage confirmed elsewhere (do not duplicate heavily here):
- (a) deactivated-user JWT rejected by get_current_user DB check:
      tests/test_auth.py::TestMe::test_me_deactivated_user_token_rejected
      tests/test_user_deactivation.py::test_existing_jwt_rejected_after_deactivation
- (b) login rejected for deactivated users:
      tests/test_auth.py::TestLogin::test_inactive_user_returns_401
      tests/test_user_deactivation.py::test_deactivated_user_login_rejected
- (d) expense create/update by deactivated users rejected (401):
      tests/test_user_deactivation.py::test_deactivated_user_cannot_create_or_edit_expense

This file adds the missing scenario:
- (c) expense create/update rejected for inactive sites (Requirements 1.4, 14.2)
"""

from decimal import Decimal

from app.models import ApprovalStatus, Expense, ExpenseItem


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _expense_payload(site, supplier, category):
    return {
        "site_id": site.id,
        "supplier_id": supplier.id,
        "category_id": category.id,
        "additional_charges": "0.00",
        "items": [
            {
                "item_name": "Bags",
                "unit": "Nos",
                "quantity": "2.000",
                "unit_price": "10.00",
            }
        ],
    }


def _draft_on_site(db, site, supplier, category, operator, admin, number):
    _ = admin
    exp = Expense(
        site_id=site.id,
        supplier_id=supplier.id,
        category_id=category.id,
        created_by=operator.id,
        expense_number=number,
        subtotal=Decimal("100.00"),
        additional_charges=Decimal("0.00"),
        total_amount=Decimal("100.00"),
        approval_status=ApprovalStatus.DRAFT,
    )
    db.add(exp)
    db.flush()
    db.add(ExpenseItem(
        expense_id=exp.id,
        item_name="Nails",
        unit="Kg",
        quantity=Decimal("1.000"),
        unit_price=Decimal("100.00"),
        line_total=Decimal("100.00"),
    ))
    db.flush()
    return exp


# ── (c) Expense create rejected for inactive sites ───────────────────────────

def test_operator_cannot_create_expense_on_inactive_site(
    client, operator_token, inactive_site, supplier, category
):
    resp = client.post(
        "/api/v1/expenses",
        json=_expense_payload(inactive_site, supplier, category),
        headers=_auth(operator_token),
    )
    assert resp.status_code == 400
    assert "inactive site" in resp.json()["detail"]


def test_expense_create_rejected_after_site_deactivation(
    client, admin_token, operator_token, active_site, supplier, category,
    active_assignment,
):
    _ = active_assignment
    resp = client.patch(
        f"/api/v1/sites/{active_site.id}/deactivate",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200

    resp = client.post(
        "/api/v1/expenses",
        json=_expense_payload(active_site, supplier, category),
        headers=_auth(operator_token),
    )
    assert resp.status_code == 400
    assert "inactive site" in resp.json()["detail"]


# ── (c) Expense update rejected for inactive sites ───────────────────────────

def test_operator_cannot_update_expense_on_inactive_site(
    client, db, operator_token, operator_user,
    inactive_site, supplier, category,
):
    exp = _draft_on_site(
        db, inactive_site, supplier, category, operator_user, None,
        "EXP-SEC-01",
    )

    resp = client.patch(
        f"/api/v1/expenses/{exp.id}",
        json={"notes": "trying to edit on an inactive site"},
        headers=_auth(operator_token),
    )
    assert resp.status_code == 400
    assert "inactive site" in resp.json()["detail"]


def test_expense_update_rejected_after_site_deactivation(
    client, admin_token, operator_token, draft_expense, active_site
):
    resp = client.patch(
        f"/api/v1/sites/{active_site.id}/deactivate",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200

    resp = client.patch(
        f"/api/v1/expenses/{draft_expense.id}",
        json={"notes": "edit after site deactivation"},
        headers=_auth(operator_token),
    )
    assert resp.status_code == 400
    assert "inactive site" in resp.json()["detail"]


# ── (d) re-anchored: deactivated operator cannot create/update ───────────────
# (primary coverage lives in test_user_deactivation.py; one guard here for
#  the inactive-site path so both checks cannot mask each other)

def test_deactivated_operator_cannot_create_expense_on_active_site(
    client, admin_token, operator_token, operator_user,
    active_site, supplier, category, active_assignment,
):
    _ = active_assignment
    resp = client.patch(
        f"/api/v1/users/{operator_user.id}/deactivate",
        headers=_auth(admin_token),
    )
    assert resp.status_code == 200

    created = client.post(
        "/api/v1/expenses",
        json=_expense_payload(active_site, supplier, category),
        headers=_auth(operator_token),
    )
    assert created.status_code == 401
