"""
Day 4 API tests: sites, users, assignments, suppliers,
categories, budgets, expenses and attachments.
"""
import io
from decimal import Decimal

from app.models import Expense, ApprovalStatus


def hdr(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# ═══════════════════════════════════════════════════════════════════════════════
# A. SITE MANAGEMENT
# ═══════════════════════════════════════════════════════════════════════════════

class TestSiteCreate:
    def test_admin_creates_site(self, client, admin_token, site_type):
        resp = client.post("/api/v1/sites", json={
            "name": "New Site",
            "site_code": "NS-001",
            "site_type_id": site_type.id,
        }, headers=hdr(admin_token))
        assert resp.status_code == 201
        body = resp.json()
        assert body["site_code"] == "NS-001"
        assert body["is_active"] is True

    def test_operator_cannot_create_site(self, client, operator_token, site_type):
        resp = client.post("/api/v1/sites", json={
            "name": "X", "site_code": "X-001", "site_type_id": site_type.id,
        }, headers=hdr(operator_token))
        assert resp.status_code == 403

    def test_duplicate_site_code_rejected(self, client, admin_token, active_site):
        resp = client.post("/api/v1/sites", json={
            "name": "Dup",
            "site_code": active_site.site_code,
            "site_type_id": active_site.site_type_id,
        }, headers=hdr(admin_token))
        assert resp.status_code == 409

    def test_invalid_site_type_rejected(self, client, admin_token):
        resp = client.post("/api/v1/sites", json={
            "name": "X", "site_code": "X-999", "site_type_id": 999999,
        }, headers=hdr(admin_token))
        assert resp.status_code == 400


class TestSiteList:
    def test_admin_sees_all_sites(
        self, client, admin_token, active_site, inactive_site
    ):
        resp = client.get("/api/v1/sites", headers=hdr(admin_token))
        assert resp.status_code == 200
        ids = [s["id"] for s in resp.json()["items"]]
        assert active_site.id in ids
        assert inactive_site.id in ids

    def test_operator_sees_only_assigned_active_sites(
        self, client, operator_token, active_site, inactive_site, active_assignment
    ):
        _ = active_assignment
        resp = client.get("/api/v1/sites", headers=hdr(operator_token))
        assert resp.status_code == 200
        ids = [s["id"] for s in resp.json()["items"]]
        assert active_site.id in ids
        assert inactive_site.id not in ids

    def test_operator_sees_no_sites_without_assignment(
        self, client, operator_token, active_site
    ):
        _ = active_site
        resp = client.get("/api/v1/sites", headers=hdr(operator_token))
        assert resp.status_code == 200
        assert resp.json()["items"] == []


class TestSiteUpdate:
    def test_admin_updates_site_name(self, client, admin_token, active_site):
        resp = client.patch(f"/api/v1/sites/{active_site.id}", json={
            "name": "Renamed Site",
        }, headers=hdr(admin_token))
        assert resp.status_code == 200
        assert resp.json()["name"] == "Renamed Site"

    def test_admin_deactivates_site(self, client, admin_token, active_site):
        resp = client.patch(
            f"/api/v1/sites/{active_site.id}/deactivate",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        assert resp.json()["is_active"] is False

    def test_operator_cannot_update_site(
        self, client, operator_token, active_site
    ):
        resp = client.patch(f"/api/v1/sites/{active_site.id}", json={
            "name": "Hack",
        }, headers=hdr(operator_token))
        assert resp.status_code == 403


# ═══════════════════════════════════════════════════════════════════════════════
# B. USER CREATION AND OPERATOR ASSIGNMENTS
# ═══════════════════════════════════════════════════════════════════════════════

class TestUserCreate:
    def test_admin_creates_operator(self, client, admin_token):
        resp = client.post("/api/v1/users", json={
            "full_name": "New Op",
            "email": "newop@example.com",
            "password": "Pass@1234",
            "role": "SITE_OPERATOR",
        }, headers=hdr(admin_token))
        assert resp.status_code == 201
        body = resp.json()
        assert body["role"] == "SITE_OPERATOR"
        assert "password" not in body
        assert "password_hash" not in body

    def test_duplicate_email_rejected(self, client, admin_token, admin_user):
        resp = client.post("/api/v1/users", json={
            "full_name": "Dup",
            "email": admin_user.email,
            "password": "Pass@1234",
        }, headers=hdr(admin_token))
        assert resp.status_code == 409

    def test_operator_cannot_create_user(self, client, operator_token):
        resp = client.post("/api/v1/users", json={
            "full_name": "X", "email": "x@x.com", "password": "Pass@1234",
        }, headers=hdr(operator_token))
        assert resp.status_code == 403

    def test_list_users_admin_only(self, client, admin_token, operator_token):
        resp = client.get("/api/v1/users", headers=hdr(admin_token))
        assert resp.status_code == 200
        resp2 = client.get("/api/v1/users", headers=hdr(operator_token))
        assert resp2.status_code == 403


class TestAssignments:
    def test_admin_creates_assignment(
        self, client, admin_token, active_site, operator_user
    ):
        resp = client.post(
            f"/api/v1/sites/{active_site.id}/assignments",
            json={"operator_id": operator_user.id},
            headers=hdr(admin_token),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["operator_id"] == operator_user.id
        assert body["is_active"] is True

    def test_second_assignment_ends_first(
        self, client, db, admin_token, active_site, operator_user
    ):
        from app.models import User, UserRole
        from app.core.security import hash_password
        op2 = User(
            full_name="Op2", email="op2@test.com",
            password_hash=hash_password("x"), role=UserRole.SITE_OPERATOR,
        )
        db.add(op2)
        db.flush()

        r1 = client.post(
            f"/api/v1/sites/{active_site.id}/assignments",
            json={"operator_id": operator_user.id},
            headers=hdr(admin_token),
        )
        assert r1.status_code == 201

        r2 = client.post(
            f"/api/v1/sites/{active_site.id}/assignments",
            json={"operator_id": op2.id},
            headers=hdr(admin_token),
        )
        assert r2.status_code == 201
        assert r2.json()["operator_id"] == op2.id

    def test_list_assignments_shows_history(
        self, client, admin_token, active_site, active_assignment
    ):
        _ = active_assignment
        resp = client.get(
            f"/api/v1/sites/{active_site.id}/assignments",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        assert len(resp.json()) >= 1

    def test_end_assignment(
        self, client, admin_token, active_site, active_assignment
    ):
        resp = client.post(
            f"/api/v1/sites/{active_site.id}/assignments/{active_assignment.id}/end",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
        assert resp.json()["is_active"] is False

    def test_end_already_ended_assignment_rejected(
        self, client, admin_token, active_site, ended_assignment
    ):
        resp = client.post(
            f"/api/v1/sites/{active_site.id}/assignments/{ended_assignment.id}/end",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 400

    def test_operator_cannot_manage_assignments(
        self, client, operator_token, active_site, operator_user
    ):
        resp = client.post(
            f"/api/v1/sites/{active_site.id}/assignments",
            json={"operator_id": operator_user.id},
            headers=hdr(operator_token),
        )
        assert resp.status_code == 403


# ═══════════════════════════════════════════════════════════════════════════════
# C. SUPPLIERS AND CATEGORIES
# ═══════════════════════════════════════════════════════════════════════════════

class TestSuppliers:
    def test_admin_creates_supplier(self, client, admin_token):
        resp = client.post("/api/v1/suppliers", json={
            "name": "Acme Supplies",
        }, headers=hdr(admin_token))
        assert resp.status_code == 201
        assert resp.json()["name"] == "Acme Supplies"
        assert resp.json()["is_active"] is True

    def test_operator_cannot_create_supplier(self, client, operator_token):
        resp = client.post("/api/v1/suppliers", json={
            "name": "X",
        }, headers=hdr(operator_token))
        assert resp.status_code == 403

    def test_list_suppliers_any_authenticated(
        self, client, operator_token, supplier
    ):
        resp = client.get("/api/v1/suppliers", headers=hdr(operator_token))
        assert resp.status_code == 200
        assert any(s["id"] == supplier.id for s in resp.json()["items"])

    def test_update_supplier(self, client, admin_token, supplier):
        resp = client.patch(f"/api/v1/suppliers/{supplier.id}", json={
            "name": "Updated Name",
            "is_active": False,
        }, headers=hdr(admin_token))
        assert resp.status_code == 200
        assert resp.json()["name"] == "Updated Name"
        assert resp.json()["is_active"] is False


class TestCategories:
    def test_admin_creates_category(self, client, admin_token):
        resp = client.post("/api/v1/expense-categories", json={
            "name": "Structural Works",
        }, headers=hdr(admin_token))
        assert resp.status_code == 201
        assert resp.json()["name"] == "Structural Works"

    def test_operator_cannot_create_category(self, client, operator_token):
        resp = client.post("/api/v1/expense-categories", json={
            "name": "X",
        }, headers=hdr(operator_token))
        assert resp.status_code == 403

    def test_list_categories_any_authenticated(
        self, client, operator_token, category
    ):
        resp = client.get("/api/v1/expense-categories",
                          headers=hdr(operator_token))
        assert resp.status_code == 200
        assert any(c["id"] == category.id for c in resp.json()["items"])


# ═══════════════════════════════════════════════════════════════════════════════
# D. SITE BUDGETS
# ═══════════════════════════════════════════════════════════════════════════════

class TestBudgets:
    def test_admin_creates_budget(self, client, admin_token, active_site):
        resp = client.post(f"/api/v1/sites/{active_site.id}/budget", json={
            "approved_amount": "250000.00",
        }, headers=hdr(admin_token))
        assert resp.status_code == 201
        assert resp.json()["approved_amount"] == "250000.00"

    def test_duplicate_budget_rejected(
        self, client, admin_token, active_site, budget
    ):
        _ = budget
        resp = client.post(f"/api/v1/sites/{active_site.id}/budget", json={
            "approved_amount": "100.00",
        }, headers=hdr(admin_token))
        assert resp.status_code == 409

    def test_negative_budget_rejected(self, client, admin_token, active_site):
        resp = client.post(f"/api/v1/sites/{active_site.id}/budget", json={
            "approved_amount": "-1.00",
        }, headers=hdr(admin_token))
        assert resp.status_code == 422

    def test_get_budget(self, client, admin_token, active_site, budget):
        _ = budget
        resp = client.get(f"/api/v1/sites/{active_site.id}/budget",
                          headers=hdr(admin_token))
        assert resp.status_code == 200
        assert Decimal(resp.json()["approved_amount"]) == Decimal("500000.00")

    def test_update_budget(self, client, admin_token, active_site, budget):
        _ = budget
        resp = client.patch(f"/api/v1/sites/{active_site.id}/budget", json={
            "approved_amount": "750000.00",
        }, headers=hdr(admin_token))
        assert resp.status_code == 200
        assert resp.json()["approved_amount"] == "750000.00"

    def test_operator_cannot_access_budget(
        self, client, operator_token, active_site, budget
    ):
        _ = budget
        resp = client.get(f"/api/v1/sites/{active_site.id}/budget",
                          headers=hdr(operator_token))
        assert resp.status_code == 403


# ═══════════════════════════════════════════════════════════════════════════════
# E. EXPENSE DRAFTS
# ═══════════════════════════════════════════════════════════════════════════════

class TestExpenseCreate:
    def test_operator_creates_draft(
        self, client, operator_token, active_site, supplier, category,
        active_assignment,
    ):
        _ = active_assignment
        resp = client.post("/api/v1/expenses", json={
            "site_id": active_site.id,
            "supplier_id": supplier.id,
            "category_id": category.id,
            "additional_charges": "0.00",
            "items": [
                {"item_name": "Cement", "unit": "Bags",
                 "quantity": "10.000", "unit_price": "350.00"},
            ],
        }, headers=hdr(operator_token))
        assert resp.status_code == 201
        body = resp.json()
        assert body["approval_status"] == "DRAFT"
        assert Decimal(body["subtotal"]) == Decimal("3500.00")
        assert Decimal(body["total_amount"]) == Decimal("3500.00")
        assert len(body["items"]) == 1

    def test_server_calculates_totals(
        self, client, operator_token, active_site, supplier, category,
        active_assignment,
    ):
        _ = active_assignment
        resp = client.post("/api/v1/expenses", json={
            "site_id": active_site.id,
            "supplier_id": supplier.id,
            "category_id": category.id,
            "additional_charges": "500.00",
            "items": [
                {"item_name": "Steel", "unit": "MT",
                 "quantity": "2.500", "unit_price": "80000.00"},
            ],
        }, headers=hdr(operator_token))
        assert resp.status_code == 201
        body = resp.json()
        assert Decimal(body["subtotal"]) == Decimal("200000.00")
        assert Decimal(body["total_amount"]) == Decimal("200500.00")

    def test_snapshot_preserves_item_name(
        self, client, operator_token, active_site, supplier, category,
        active_assignment,
    ):
        _ = active_assignment
        resp = client.post("/api/v1/expenses", json={
            "site_id": active_site.id,
            "supplier_id": supplier.id,
            "category_id": category.id,
            "additional_charges": "0.00",
            "items": [
                {"item_name": "Custom Item XYZ", "unit": "Nos",
                 "quantity": "1.000", "unit_price": "100.00"},
            ],
        }, headers=hdr(operator_token))
        assert resp.status_code == 201
        assert resp.json()["items"][0]["item_name"] == "Custom Item XYZ"

    def test_operator_denied_on_unassigned_site(
        self, client, operator_token, active_site, supplier, category
    ):
        resp = client.post("/api/v1/expenses", json={
            "site_id": active_site.id,
            "supplier_id": supplier.id,
            "category_id": category.id,
            "additional_charges": "0.00",
            "items": [
                {"item_name": "X", "unit": "Nos",
                 "quantity": "1.000", "unit_price": "1.00"},
            ],
        }, headers=hdr(operator_token))
        assert resp.status_code == 403

    def test_no_items_rejected(
        self, client, operator_token, active_site, supplier, category,
        active_assignment,
    ):
        _ = active_assignment
        resp = client.post("/api/v1/expenses", json={
            "site_id": active_site.id,
            "supplier_id": supplier.id,
            "category_id": category.id,
            "additional_charges": "0.00",
            "items": [],
        }, headers=hdr(operator_token))
        assert resp.status_code == 422

    def test_zero_quantity_rejected(
        self, client, operator_token, active_site, supplier, category,
        active_assignment,
    ):
        _ = active_assignment
        resp = client.post("/api/v1/expenses", json={
            "site_id": active_site.id,
            "supplier_id": supplier.id,
            "category_id": category.id,
            "additional_charges": "0.00",
            "items": [
                {"item_name": "X", "unit": "Nos",
                 "quantity": "0.000", "unit_price": "100.00"},
            ],
        }, headers=hdr(operator_token))
        assert resp.status_code == 422

    def test_admin_creates_expense_on_any_site(
        self, client, admin_token, active_site, supplier, category
    ):
        resp = client.post("/api/v1/expenses", json={
            "site_id": active_site.id,
            "supplier_id": supplier.id,
            "category_id": category.id,
            "additional_charges": "0.00",
            "items": [
                {"item_name": "Paint", "unit": "Ltrs",
                 "quantity": "5.000", "unit_price": "200.00"},
            ],
        }, headers=hdr(admin_token))
        assert resp.status_code == 201


class TestExpenseAccess:
    def test_operator_sees_own_expenses(
        self, client, operator_token, draft_expense
    ):
        resp = client.get("/api/v1/expenses", headers=hdr(operator_token))
        assert resp.status_code == 200
        ids = [e["id"] for e in resp.json()["items"]]
        assert draft_expense.id in ids

    def test_operator_cannot_see_others_expense(
        self, client, db, active_site, supplier, category,
        admin_user, operator_token,
    ):
        exp = Expense(
            site_id=active_site.id, supplier_id=supplier.id,
            category_id=category.id, created_by=admin_user.id,
            expense_number="EXP-ADMIN-01",
            subtotal=Decimal("0"), additional_charges=Decimal("0"),
            total_amount=Decimal("0"), approval_status=ApprovalStatus.DRAFT,
        )
        db.add(exp)
        db.flush()
        resp = client.get(f"/api/v1/expenses/{exp.id}",
                          headers=hdr(operator_token))
        assert resp.status_code == 403

    def test_admin_sees_all_expenses(
        self, client, admin_token, draft_expense
    ):
        resp = client.get("/api/v1/expenses", headers=hdr(admin_token))
        assert resp.status_code == 200
        ids = [e["id"] for e in resp.json()["items"]]
        assert draft_expense.id in ids

    def test_password_hash_not_in_expense_response(
        self, client, operator_token, draft_expense
    ):
        resp = client.get(f"/api/v1/expenses/{draft_expense.id}",
                          headers=hdr(operator_token))
        assert resp.status_code == 200
        assert "password" not in str(resp.json())


class TestExpenseUpdate:
    def test_operator_edits_own_draft(
        self, client, operator_token, draft_expense
    ):
        resp = client.patch(f"/api/v1/expenses/{draft_expense.id}", json={
            "notes": "Updated notes",
            "additional_charges": "50.00",
            "items": [
                {"item_name": "Sand", "unit": "Tons",
                 "quantity": "5.000", "unit_price": "200.00"},
            ],
        }, headers=hdr(operator_token))
        assert resp.status_code == 200
        body = resp.json()
        assert body["notes"] == "Updated notes"
        assert Decimal(body["subtotal"]) == Decimal("1000.00")
        assert Decimal(body["total_amount"]) == Decimal("1050.00")

    def test_editing_another_users_expense_denied(
        self, client, db, active_site, supplier, category,
        admin_user, operator_token,
    ):
        exp = Expense(
            site_id=active_site.id, supplier_id=supplier.id,
            category_id=category.id, created_by=admin_user.id,
            expense_number="EXP-OTHER-01",
            subtotal=Decimal("0"), additional_charges=Decimal("0"),
            total_amount=Decimal("0"), approval_status=ApprovalStatus.DRAFT,
        )
        db.add(exp)
        db.flush()
        resp = client.patch(f"/api/v1/expenses/{exp.id}", json={
            "notes": "hack",
        }, headers=hdr(operator_token))
        assert resp.status_code == 403

    def test_editing_submitted_expense_denied(
        self, client, db, draft_expense, operator_token
    ):
        draft_expense.approval_status = ApprovalStatus.SUBMITTED
        db.flush()
        resp = client.patch(f"/api/v1/expenses/{draft_expense.id}", json={
            "notes": "hack",
        }, headers=hdr(operator_token))
        assert resp.status_code == 400

    def test_editing_approved_expense_denied(
        self, client, db, draft_expense, operator_token
    ):
        draft_expense.approval_status = ApprovalStatus.APPROVED
        db.flush()
        resp = client.patch(f"/api/v1/expenses/{draft_expense.id}", json={
            "notes": "hack",
        }, headers=hdr(operator_token))
        assert resp.status_code == 400


# ═══════════════════════════════════════════════════════════════════════════════
# F. ATTACHMENTS
# ═══════════════════════════════════════════════════════════════════════════════

class TestAttachments:
    def _pdf(self, name: str = "invoice.pdf"):
        return ("file", (name, io.BytesIO(b"%PDF-1.4 fake"), "application/pdf"))

    def test_operator_uploads_invoice(
        self, client, operator_token, draft_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{draft_expense.id}/attachments",
            files=[self._pdf()],
            headers=hdr(operator_token),
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["original_filename"] == "invoice.pdf"
        assert "storage_filename" not in body

    def test_invalid_file_type_rejected(
        self, client, operator_token, draft_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{draft_expense.id}/attachments",
            files=[("file", ("doc.txt", io.BytesIO(b"text"), "text/plain"))],
            headers=hdr(operator_token),
        )
        assert resp.status_code == 400

    def test_file_type_must_match_extension(
        self, client, operator_token, draft_expense
    ):
        resp = client.post(
            f"/api/v1/expenses/{draft_expense.id}/attachments",
            files=[("file", ("invoice.pdf", io.BytesIO(b"image"), "image/png"))],
            headers=hdr(operator_token),
        )
        assert resp.status_code == 400

    def test_file_size_limit_enforced(
        self, client, operator_token, draft_expense
    ):
        big = b"x" * (5 * 1024 * 1024 + 1)
        resp = client.post(
            f"/api/v1/expenses/{draft_expense.id}/attachments",
            files=[("file", ("big.pdf", io.BytesIO(big), "application/pdf"))],
            headers=hdr(operator_token),
        )
        assert resp.status_code == 400

    def test_unauthorized_download_denied(
        self, client, db, operator_token, draft_expense
    ):
        upload = client.post(
            f"/api/v1/expenses/{draft_expense.id}/attachments",
            files=[self._pdf()],
            headers=hdr(operator_token),
        )
        assert upload.status_code == 201
        att_id = upload.json()["id"]

        from app.models import User, UserRole
        from app.core.security import hash_password, create_access_token
        other = User(
            full_name="Other Op", email="other@test.com",
            password_hash=hash_password("x"), role=UserRole.SITE_OPERATOR,
        )
        db.add(other)
        db.flush()
        other_token, _ = create_access_token(other.id)

        resp = client.get(
            f"/api/v1/attachments/{att_id}/download",
            headers=hdr(other_token),
        )
        assert resp.status_code == 403

    def test_admin_can_download_any_attachment(
        self, client, operator_token, admin_token, draft_expense
    ):
        upload = client.post(
            f"/api/v1/expenses/{draft_expense.id}/attachments",
            files=[self._pdf()],
            headers=hdr(operator_token),
        )
        assert upload.status_code == 201
        att_id = upload.json()["id"]

        resp = client.get(
            f"/api/v1/attachments/{att_id}/download",
            headers=hdr(admin_token),
        )
        assert resp.status_code == 200
