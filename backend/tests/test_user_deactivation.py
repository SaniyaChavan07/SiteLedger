"""
User (operator) deactivation / reactivation tests — task 2.3.

Covers:
- Admin-only PATCH /users/{id}/deactivate and /users/{id}/reactivate
- Login rejection for deactivated users
- Existing JWT rejection via get_current_user DB check
- Deactivated user cannot create/edit expenses
- All active assignments ended (is_active=False, ended_at set)
- Historical rows (expenses, approvals) preserved
- Reactivation does NOT restore assignments (even when site is
  left without any active operator)
- Operators get 403 on both endpoints
- Guard cases: self-deactivation, another ADMIN, unknown user,
  already-inactive target
- Audit entry content (email, role, ended assignment ids; no
  password/token material)

Runs against the dedicated PostgreSQL test DB via conftest.
"""
from app.core.security import create_access_token
from app.models import AuditLog, SiteAssignment, UserRole


def _deactivate(client, admin_token, user_id):
    return client.patch(
        f"/api/v1/users/{user_id}/deactivate",
        headers={"Authorization": f"Bearer {admin_token}"},
    )


def _reactivate(client, admin_token, user_id):
    return client.patch(
        f"/api/v1/users/{user_id}/reactivate",
        headers={"Authorization": f"Bearer {admin_token}"},
    )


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


# ── Core deactivation flow ───────────────────────────────────────────────────

def test_deactivate_operator_sets_inactive_and_ends_assignments(
    client, admin_token, operator_user, active_assignment, db
):
    resp = _deactivate(client, admin_token, operator_user.id)
    assert resp.status_code == 200
    body = resp.json()
    assert body["id"] == operator_user.id
    assert body["is_active"] is False

    db.refresh(active_assignment)
    assert active_assignment.is_active is False
    assert active_assignment.ended_at is not None


def test_deactivation_writes_audit_entry_with_safe_metadata(
    client, admin_token, operator_user, active_assignment, db
):
    _ = (active_assignment, db)
    _deactivate(client, admin_token, operator_user.id)

    entry = (
        db.query(AuditLog)
        .filter(
            AuditLog.action == "USER_DEACTIVATED",
            AuditLog.entity_type == "user",
            AuditLog.entity_id == operator_user.id,
        )
        .one()
    )
    meta = entry.metadata_json or {}
    assert meta["email"] == operator_user.email
    assert meta["role"] == "SITE_OPERATOR"
    assert active_assignment.id in meta["ended_assignment_ids"]
    # No password/token material may ever be logged
    for key in meta:
        lowered = key.lower()
        assert "password" not in lowered
        assert "token" not in lowered
        assert "hash" not in lowered
    assert "password" not in str(meta).lower()


def test_deactivated_user_login_rejected(client, admin_token, operator_user):
    _deactivate(client, admin_token, operator_user.id)
    resp = client.post(
        "/api/v1/auth/login",
        json={
            "email": operator_user.email,
            "password": "Operator@123",
        },
    )
    assert resp.status_code == 401


def test_existing_jwt_rejected_after_deactivation(
    client, admin_token, operator_user
):
    # Mint a token BEFORE deactivation, then use it after.
    token, _ = create_access_token(operator_user.id)
    resp = _deactivate(client, admin_token, operator_user.id)
    assert resp.status_code == 200

    me = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert me.status_code == 401


def test_deactivated_user_cannot_create_or_edit_expense(
    client, admin_token, operator_user, operator_token,
    active_site, supplier, category,
    draft_expense, db
):
    _ = db
    # Deactivate, then try to create an expense with the (still
    # cryptographically valid) JWT → rejected by the DB is_active check.
    resp = _deactivate(client, admin_token, operator_user.id)
    assert resp.status_code == 200

    created = client.post(
        "/api/v1/expenses",
        json=_expense_payload(active_site, supplier, category),
        headers={"Authorization": f"Bearer {operator_token}"},
    )
    assert created.status_code == 401

    edited = client.patch(
        f"/api/v1/expenses/{draft_expense.id}",
        json={"notes": "still trying to edit"},
        headers={"Authorization": f"Bearer {operator_token}"},
    )
    assert edited.status_code == 401


# ── Historical preservation ──────────────────────────────────────────────────

def test_historical_rows_preserved_after_deactivation(
    client, admin_token, admin_user, operator_user,
    submitted_expense, active_site, supplier, category, db
):
    # approved_expense fixture conflicts with submitted_expense's active
    # assignment (one active assignment per site), so build it on a
    # second site instead.
    from app.models import Expense, ApprovalStatus, ExpenseItem
    from decimal import Decimal
    from datetime import datetime, timezone

    second_site = type(active_site)(
        name="History Site Two",
        site_code="HIST-002",
        site_type_id=active_site.site_type_id,
        is_active=True,
    )
    db.add(second_site)
    db.flush()

    second_assignment = SiteAssignment(
        site_id=second_site.id,
        operator_id=operator_user.id,
        assigned_by=admin_user.id,
        is_active=True,
    )
    db.add(second_assignment)
    db.flush()
    _ = second_assignment  # (assignment auto-ended by deactivation below)

    approved_expense2 = Expense(
        site_id=second_site.id,
        supplier_id=supplier.id,
        category_id=category.id,
        created_by=operator_user.id,
        expense_number="EXP-HIST-02",
        subtotal=Decimal("3000.00"),
        additional_charges=Decimal("0.00"),
        total_amount=Decimal("3000.00"),
        approval_status=ApprovalStatus.APPROVED,
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(approved_expense2)
    db.flush()
    db.add(ExpenseItem(
        expense_id=approved_expense2.id,
        item_name="Sand",
        unit="Ton",
        quantity=Decimal("3.000"),
        unit_price=Decimal("1000.00"),
        line_total=Decimal("3000.00"),
    ))
    db.flush()

    resp = _deactivate(client, admin_token, operator_user.id)
    assert resp.status_code == 200

    db.refresh(submitted_expense)
    assert submitted_expense.id is not None

    # Admin can still read the full expense history
    for expense_id in (submitted_expense.id, approved_expense2.id):
        got = client.get(
            f"/api/v1/expenses/{expense_id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert got.status_code == 200
        assert got.json()["created_by"] == operator_user.id


# ── Reactivation ─────────────────────────────────────────────────────────────

def test_reactivation_does_not_restore_assignments(
    client, admin_token, operator_user, active_assignment, db
):
    _deactivate(client, admin_token, operator_user.id)

    resp = _reactivate(client, admin_token, operator_user.id)
    assert resp.status_code == 200
    assert resp.json()["is_active"] is True

    # The ended assignment stays ended — never restored
    db.refresh(active_assignment)
    assert active_assignment.is_active is False
    assert active_assignment.ended_at is not None

    # The site now has NO active assignment (the ended one is the only
    # one), yet reactivation still must not create a new one.
    active_count = (
        db.query(SiteAssignment)
        .filter(
            SiteAssignment.site_id == active_assignment.site_id,
            SiteAssignment.is_active.is_(True),
        )
        .count()
    )
    assert active_count == 0

    entry = (
        db.query(AuditLog)
        .filter(
            AuditLog.action == "USER_REACTIVATED",
            AuditLog.entity_id == operator_user.id,
        )
        .one()
    )
    assert (entry.metadata_json or {}).get("assignments_restored") == "none"


def test_reactivated_user_can_login_but_not_create_expense_without_assignment(
    client, admin_token, operator_user, active_site, supplier, category,
    active_assignment, db
):
    _ = (active_assignment, db)
    _deactivate(client, admin_token, operator_user.id)
    _reactivate(client, admin_token, operator_user.id)

    # Login works again
    login = client.post(
        "/api/v1/auth/login",
        json={"email": operator_user.email, "password": "Operator@123"},
    )
    assert login.status_code == 200
    fresh_token = login.json()["access_token"]

    # But the assignment stays ended → creating an expense is refused
    created = client.post(
        "/api/v1/expenses",
        json=_expense_payload(active_site, supplier, category),
        headers={"Authorization": f"Bearer {fresh_token}"},
    )
    assert created.status_code == 403
    assert created.json()["detail"] == "Not assigned to this site"


# ── Authorization / guard cases ───────────────────────────────────────────────

def test_operator_cannot_call_deactivate_or_reactivate(
    client, operator_token, second_operator
):
    resp = client.patch(
        f"/api/v1/users/{second_operator.id}/deactivate",
        headers={"Authorization": f"Bearer {operator_token}"},
    )
    assert resp.status_code == 403

    resp = client.patch(
        f"/api/v1/users/{second_operator.id}/reactivate",
        headers={"Authorization": f"Bearer {operator_token}"},
    )
    assert resp.status_code == 403


def test_unauthenticated_call_rejected(client, operator_user):
    resp = client.patch(f"/api/v1/users/{operator_user.id}/deactivate")
    assert resp.status_code in (401, 403)


def test_admin_cannot_deactivate_self(client, admin_token, admin_user):
    resp = _deactivate(client, admin_token, admin_user.id)
    assert resp.status_code == 400


def test_admin_cannot_deactivate_another_admin(
    client, admin_token, admin_user, db
):
    other_admin = type(admin_user)(
        full_name="Second Admin",
        email="admin2@test.example.com",
        password_hash=admin_user.password_hash,
        role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(other_admin)
    db.flush()

    resp = _deactivate(client, admin_token, other_admin.id)
    assert resp.status_code == 400
    db.refresh(other_admin)
    assert other_admin.is_active is True


def test_deactivate_unknown_user_404(client, admin_token):
    resp = _deactivate(client, admin_token, 999999)
    assert resp.status_code == 404


def test_deactivate_already_inactive_user_400(
    client, admin_token, inactive_user
):
    resp = _deactivate(client, admin_token, inactive_user.id)
    assert resp.status_code == 400


def test_reactivate_already_active_user_400(
    client, admin_token, operator_user
):
    resp = _reactivate(client, admin_token, operator_user.id)
    assert resp.status_code == 400


def test_reactivate_unknown_user_404(client, admin_token):
    resp = _reactivate(client, admin_token, 999999)
    assert resp.status_code == 404


# ── Multi-assignment deactivation ─────────────────────────────────────────────

def test_deactivate_operator_with_multiple_assignments_ends_all(
    client, admin_token, admin_user, operator_user, active_site, db
):
    """
    An operator active on more than one site must have ALL active assignments
    ended in the same deactivation transaction; none must be missed.
    """
    from app.models import SiteType, Site

    site_type = SiteType(name="Multi-Assignment Type")
    db.add(site_type)
    db.flush()

    site_b = Site(name="Site B", site_code="MULTI-002",
                  site_type_id=site_type.id, is_active=True)
    site_c = Site(name="Site C", site_code="MULTI-003",
                  site_type_id=site_type.id, is_active=True)
    db.add(site_b)
    db.add(site_c)
    db.flush()

    # Three active assignments: active_site (created by fixture is not in this
    # test's db — we build a fresh one on active_site explicitly)
    assign_a = SiteAssignment(
        site_id=active_site.id,
        operator_id=operator_user.id,
        assigned_by=admin_user.id,
        is_active=True,
    )
    assign_b = SiteAssignment(
        site_id=site_b.id,
        operator_id=operator_user.id,
        assigned_by=admin_user.id,
        is_active=True,
    )
    assign_c = SiteAssignment(
        site_id=site_c.id,
        operator_id=operator_user.id,
        assigned_by=admin_user.id,
        is_active=True,
    )
    db.add(assign_a)
    db.add(assign_b)
    db.add(assign_c)
    db.flush()

    resp = client.patch(
        f"/api/v1/users/{operator_user.id}/deactivate",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 200

    for assign in (assign_a, assign_b, assign_c):
        db.refresh(assign)
        assert assign.is_active is False, f"Assignment {assign.id} still active"
        assert assign.ended_at is not None, f"Assignment {assign.id} has no ended_at"

    # All three ids appear in the audit metadata
    entry = (
        db.query(AuditLog)
        .filter(
            AuditLog.action == "USER_DEACTIVATED",
            AuditLog.entity_id == operator_user.id,
        )
        .one()
    )
    ended_ids = set((entry.metadata_json or {}).get("ended_assignment_ids", []))
    assert assign_a.id in ended_ids
    assert assign_b.id in ended_ids
    assert assign_c.id in ended_ids
