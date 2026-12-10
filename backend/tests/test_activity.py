# pyright: reportUnusedVariable=false
"""
Tests for GET /api/v1/activity (audit trail feed).

Coverage:
- Admin sees all entries
- Operator sees only own scope (own actions, assigned-site entities,
  own-expense entities); other operators' private actions absent
- Filters: user, action, entity_type, date range, site
- Pagination contract shape (items/total/page/page_size/total_pages)
- 401 when unauthenticated
"""
from datetime import datetime, timezone
from decimal import Decimal

from app.models import Expense, ApprovalStatus, Site
from app.services import audit_service


# ── Helpers ───────────────────────────────────────────────────────────────────

def _log(db, *, actor_id, action, entity_type, entity_id,
         description="test entry", created_at=None, metadata=None):
    entry = audit_service.log(
        db,
        actor_user_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        description=description,
        metadata=metadata,
    )
    if created_at is not None:
        entry.created_at = created_at
        db.flush()
    return entry


def _make_site(db, site_type, name, code):
    site = Site(name=name, site_code=code, site_type_id=site_type.id, is_active=True)
    db.add(site)
    db.flush()
    return site


def _make_expense(db, site, supplier, category, created_by, number):
    exp = Expense(
        site_id=site.id,
        supplier_id=supplier.id,
        category_id=category.id,
        created_by=created_by,
        expense_number=number,
        subtotal=Decimal("100.00"),
        additional_charges=Decimal("0.00"),
        total_amount=Decimal("100.00"),
        approval_status=ApprovalStatus.SUBMITTED,
        submitted_at=datetime(2024, 1, 1, tzinfo=timezone.utc),
    )
    db.add(exp)
    db.flush()
    return exp


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def _get_all(client, token, **params):
    params.setdefault("page_size", 100)
    r = client.get("/api/v1/activity", params=params, headers=_auth(token))
    assert r.status_code == 200, r.text
    return r.json()


# ── Admin visibility ──────────────────────────────────────────────────────────

class TestAdminSeesAll:
    def test_admin_sees_all_entries(self, client, admin_token, db,
                                    admin_user, operator_user, second_operator,
                                    site_type, active_site, active_assignment):
        _ = (site_type, active_assignment)
        ids = [
            _log(db, actor_id=admin_user.id, action="SITE_CREATED",
                 entity_type="site", entity_id=active_site.id).id,
            _log(db, actor_id=operator_user.id, action="EXPENSE_CREATED",
                 entity_type="expense", entity_id=42).id,
            _log(db, actor_id=second_operator.id, action="USER_UPDATED",
                 entity_type="user", entity_id=operator_user.id).id,
        ]
        body = _get_all(client, admin_token)
        returned_ids = {item["id"] for item in body["items"]}
        assert returned_ids == set(ids)
        assert body["total"] == 3

    def test_admin_sees_other_operators_private_actions(self, client, admin_token, db,
                                                        second_operator, site_type):
        _ = site_type
        entry = _log(db, actor_id=second_operator.id, action="SUPPLIER_UPDATED",
                     entity_type="supplier", entity_id=7)
        body = _get_all(client, admin_token)
        assert entry.id in {i["id"] for i in body["items"]}


# ── Operator scoping ──────────────────────────────────────────────────────────

class TestOperatorScope:
    def test_operator_sees_only_own_scope(self, client, db,
                                           admin_user, operator_user, second_operator,
                                           site_type, active_site, active_assignment,
                                           supplier, category):
        _ = (site_type, active_assignment)
        other_site = _make_site(db, site_type, "Other Site", "OTH-001")
        own_expense = _make_expense(db, active_site, supplier, category,
                                    operator_user.id, "EXP-ACT-01")
        other_expense = _make_expense(db, other_site, supplier, category,
                                      second_operator.id, "EXP-ACT-02")

        # Visible to operator 1:
        own_action = _log(db, actor_id=operator_user.id, action="EXPENSE_CREATED",
                          entity_type="expense", entity_id=own_expense.id)
        assigned_site_entity = _log(db, actor_id=second_operator.id,
                                    action="SITE_UPDATED",
                                    entity_type="site", entity_id=active_site.id)
        own_expense_entity = _log(db, actor_id=admin_user.id,
                                  action="EXPENSE_APPROVED",
                                  entity_type="expense", entity_id=own_expense.id)

        # Invisible to operator 1 (other operator's private actions):
        foreign_action = _log(db, actor_id=second_operator.id, action="SUPPLIER_UPDATED",
                              entity_type="supplier", entity_id=supplier.id)
        foreign_site_entity = _log(db, actor_id=second_operator.id, action="SITE_UPDATED",
                                   entity_type="site", entity_id=other_site.id)
        foreign_expense_entity = _log(db, actor_id=second_operator.id,
                                      action="EXPENSE_REJECTED",
                                      entity_type="expense", entity_id=other_expense.id)

        body = _get_all(client, _token_for(operator_user))
        returned_ids = {item["id"] for item in body["items"]}

        assert own_action.id in returned_ids
        assert assigned_site_entity.id in returned_ids
        assert own_expense_entity.id in returned_ids

        assert foreign_action.id not in returned_ids
        assert foreign_site_entity.id not in returned_ids
        assert foreign_expense_entity.id not in returned_ids
        assert body["total"] == 3

    def test_operator_without_assignment_sees_only_own_actions(
            self, client, db, admin_user, second_operator, site_type, active_site):
        _ = site_type
        entry = _log(db, actor_id=second_operator.id, action="CATEGORY_CREATED",
                     entity_type="expense_category", entity_id=1)
        # Another actor's site-entity entry for a site the operator is
        # NOT assigned to -> must stay hidden.
        _log(db, actor_id=admin_user.id, action="SITE_UPDATED",
             entity_type="site", entity_id=active_site.id)

        body = _get_all(client, _token_for(second_operator))
        assert {i["id"] for i in body["items"]} == {entry.id}
        assert body["total"] == 1


# ── Filters ───────────────────────────────────────────────────────────────────

class TestFilters:
    def test_filter_by_user(self, client, admin_token, db, admin_user, operator_user):
        a = _log(db, actor_id=admin_user.id, action="SITE_CREATED",
                 entity_type="site", entity_id=1)
        b = _log(db, actor_id=operator_user.id, action="SITE_UPDATED",
                 entity_type="site", entity_id=2)

        body = _get_all(client, admin_token, user=admin_user.id)
        assert {i["id"] for i in body["items"]} == {a.id}

        body = _get_all(client, admin_token, user=operator_user.id)
        assert {i["id"] for i in body["items"]} == {b.id}

    def test_filter_by_action(self, client, admin_token, db, admin_user):
        a = _log(db, actor_id=admin_user.id, action="SITE_CREATED",
                 entity_type="site", entity_id=1)
        _log(db, actor_id=admin_user.id, action="SITE_DEACTIVATED",
             entity_type="site", entity_id=1)

        body = _get_all(client, admin_token, action="SITE_CREATED")
        assert {i["id"] for i in body["items"]} == {a.id}

    def test_filter_by_entity_type(self, client, admin_token, db, admin_user):
        e = _log(db, actor_id=admin_user.id, action="EXPENSE_APPROVED",
                 entity_type="expense", entity_id=5)
        _log(db, actor_id=admin_user.id, action="SITE_UPDATED",
             entity_type="site", entity_id=5)

        body = _get_all(client, admin_token, entity_type="expense")
        assert {i["id"] for i in body["items"]} == {e.id}

    def test_filter_by_date_range(self, client, admin_token, db, admin_user):
        from datetime import date
        old = _log(db, actor_id=admin_user.id, action="A_OLD",
                   entity_type="site", entity_id=1,
                   created_at=datetime(2024, 1, 15, tzinfo=timezone.utc))
        new = _log(db, actor_id=admin_user.id, action="A_NEW",
                   entity_type="site", entity_id=1,
                   created_at=datetime(2024, 6, 15, tzinfo=timezone.utc))

        body = _get_all(client, admin_token, date_from=date(2024, 5, 1).isoformat(),
                        date_to=date(2024, 12, 31).isoformat())
        assert {i["id"] for i in body["items"]} == {new.id}

        body = _get_all(client, admin_token, date_from=date(2024, 1, 1).isoformat(),
                        date_to=date(2024, 3, 31).isoformat())
        assert {i["id"] for i in body["items"]} == {old.id}

    def test_filter_by_site(self, client, admin_token, db, admin_user, active_site):
        site_entry = _log(db, actor_id=admin_user.id, action="SITE_UPDATED",
                          entity_type="site", entity_id=active_site.id)
        _log(db, actor_id=admin_user.id, action="EXPENSE_APPROVED",
             entity_type="expense", entity_id=active_site.id)

        body = _get_all(client, admin_token, site=active_site.id)
        assert {i["id"] for i in body["items"]} == {site_entry.id}

    def test_filters_apply_within_operator_scope(self, client, db, operator_user,
                                                 operator_token, active_site,
                                                 active_assignment):
        _ = active_assignment
        a = _log(db, actor_id=operator_user.id, action="EXPENSE_CREATED",
                 entity_type="expense", entity_id=9)
        _log(db, actor_id=operator_user.id, action="SITE_UPDATED",
             entity_type="site", entity_id=active_site.id)

        body = _get_all(client, operator_token, action="EXPENSE_CREATED")
        assert {i["id"] for i in body["items"]} == {a.id}


# ── Pagination contract ───────────────────────────────────────────────────────

class TestPaginationContract:
    def test_shape_and_partition(self, client, admin_token, db, admin_user):
        ids = [
            _log(db, actor_id=admin_user.id, action=f"A{i:02d}",
                 entity_type="site", entity_id=i).id
            for i in range(12)
        ]

        r = client.get("/api/v1/activity",
                       params={"page": 1, "page_size": 5},
                       headers=_auth(admin_token))
        assert r.status_code == 200
        body = r.json()
        assert set(body.keys()) == {"items", "total", "page", "page_size",
                                    "total_pages"}
        assert body["total"] == 12
        assert body["page"] == 1
        assert body["page_size"] == 5
        assert body["total_pages"] == 3
        assert len(body["items"]) == 5

        # Partition: all pages concatenated = full set, no duplicates
        collected = []
        for page in (1, 2, 3):
            r = client.get("/api/v1/activity",
                           params={"page": page, "page_size": 5},
                           headers=_auth(admin_token))
            body = r.json()
            collected.extend(i["id"] for i in body["items"])
        assert len(collected) == 12
        assert set(collected) == set(ids)
        assert len(set(collected)) == len(collected)

    def test_page_past_end_is_empty(self, client, admin_token, db, admin_user):
        _log(db, actor_id=admin_user.id, action="A", entity_type="site", entity_id=1)
        r = client.get("/api/v1/activity",
                       params={"page": 5, "page_size": 10},
                       headers=_auth(admin_token))
        body = r.json()
        assert body["items"] == []
        assert body["total"] == 1
        assert body["total_pages"] == 1

    def test_item_shape(self, client, admin_token, db, admin_user):
        entry = _log(db, actor_id=admin_user.id, action="SITE_CREATED",
                     entity_type="site", entity_id=3,
                     description="Site created",
                     metadata={"site_id": 3, "status": "active"})
        body = _get_all(client, admin_token)
        item = next(i for i in body["items"] if i["id"] == entry.id)
        assert item["actor_user_id"] == admin_user.id
        assert item["action"] == "SITE_CREATED"
        assert item["entity_type"] == "site"
        assert item["entity_id"] == 3
        assert item["description"] == "Site created"
        assert item["metadata"] == {"site_id": 3, "status": "active"}
        assert "created_at" in item and item["created_at"]


# ── Sorting allowlist ─────────────────────────────────────────────────────────

class TestSorting:
    def test_sort_by_created_at_desc(self, client, admin_token, db, admin_user):
        older = _log(db, actor_id=admin_user.id, action="A", entity_type="site",
                     entity_id=1, created_at=datetime(2024, 1, 1, tzinfo=timezone.utc))
        newer = _log(db, actor_id=admin_user.id, action="B", entity_type="site",
                     entity_id=1, created_at=datetime(2024, 2, 1, tzinfo=timezone.utc))
        body = _get_all(client, admin_token, sort="created_at", order="desc")
        ids = [i["id"] for i in body["items"]]
        assert ids.index(newer.id) < ids.index(older.id)

    def test_unknown_sort_field_rejected(self, client, admin_token):
        r = client.get("/api/v1/activity",
                       params={"sort": "actor_user_id"},
                       headers=_auth(admin_token))
        assert r.status_code == 400
        assert "not sortable" in r.json()["detail"]


# ── Auth ──────────────────────────────────────────────────────────────────────

class TestAuth:
    def test_unauthenticated_401(self, client):
        r = client.get("/api/v1/activity")
        assert r.status_code == 401

    def test_invalid_token_401(self, client):
        r = client.get("/api/v1/activity",
                       headers={"Authorization": "Bearer not-a-token"})
        assert r.status_code == 401


# ── token helper (uses same session users) ───────────────────────────────────

def _token_for(user):
    from app.core.security import create_access_token
    token, _ = create_access_token(user.id)
    return token


# ── Append-only: no mutation endpoints ───────────────────────────────────────

class TestAppendOnly:
    """
    The audit trail is append-only by design: the activity router exposes
    only GET.  Any attempt to mutate an entry (DELETE, PUT, PATCH on a
    specific audit log id) must return 405 Method Not Allowed (or 404 if
    routing doesn't even match) — never silently succeed.
    """

    def test_delete_specific_entry_not_allowed(self, client, admin_token, db, admin_user):
        entry = _log(db, actor_id=admin_user.id, action="SITE_CREATED",
                     entity_type="site", entity_id=1)
        r = client.delete(f"/api/v1/activity/{entry.id}",
                          headers=_auth(admin_token))
        # The router has no DELETE route, so the response MUST NOT be 2xx.
        assert r.status_code not in range(200, 300), (
            f"DELETE /api/v1/activity/{{id}} must not succeed (got {r.status_code})"
        )

    def test_patch_specific_entry_not_allowed(self, client, admin_token, db, admin_user):
        entry = _log(db, actor_id=admin_user.id, action="SITE_UPDATED",
                     entity_type="site", entity_id=2)
        r = client.patch(f"/api/v1/activity/{entry.id}",
                         json={"action": "TAMPERED"},
                         headers=_auth(admin_token))
        assert r.status_code not in range(200, 300), (
            f"PATCH /api/v1/activity/{{id}} must not succeed (got {r.status_code})"
        )

    def test_put_specific_entry_not_allowed(self, client, admin_token, db, admin_user):
        entry = _log(db, actor_id=admin_user.id, action="EXPENSE_APPROVED",
                     entity_type="expense", entity_id=3)
        r = client.put(f"/api/v1/activity/{entry.id}",
                       json={"action": "OVERWRITTEN"},
                       headers=_auth(admin_token))
        assert r.status_code not in range(200, 300), (
            f"PUT /api/v1/activity/{{id}} must not succeed (got {r.status_code})"
        )

    def test_delete_collection_not_allowed(self, client, admin_token):
        """No bulk-delete route exists either."""
        r = client.delete("/api/v1/activity", headers=_auth(admin_token))
        assert r.status_code not in range(200, 300), (
            f"DELETE /api/v1/activity must not succeed (got {r.status_code})"
        )

    def test_existing_entries_unmodified_across_requests(
            self, client, admin_token, db, admin_user):
        """
        Making multiple GET requests to the same entry must return consistent
        data — the entry is immutable after creation.
        """
        entry = _log(db, actor_id=admin_user.id, action="BUDGET_CREATED",
                     entity_type="budget", entity_id=99,
                     description="Budget created",
                     metadata={"amount": 50000})

        body1 = _get_all(client, admin_token)
        item1 = next(i for i in body1["items"] if i["id"] == entry.id)

        body2 = _get_all(client, admin_token)
        item2 = next(i for i in body2["items"] if i["id"] == entry.id)

        assert item1 == item2, "Audit entry must be identical across reads (immutable)"


# ── Operator scope: expired assignments ───────────────────────────────────────

class TestOperatorScopeEndedAssignment:
    """
    Operators lose site-entity visibility once their assignment ends, because
    _active_site_ids() joins on is_active=True. However, they keep visibility
    of expense entities they own (created_by), regardless of assignment state.
    """

    def test_operator_loses_site_entity_visibility_when_assignment_ends(
            self, client, db, admin_user, operator_user,
            site_type, active_site):
        _ = site_type
        """
        Site-entity audit entries are only visible to an operator while their
        assignment to that site is active. After the assignment ends the entry
        should no longer appear in the operator's feed.
        """
        from app.models import SiteAssignment
        from datetime import datetime, timezone

        # Create an assignment and log a site-entity entry while it is active.
        assignment = SiteAssignment(
            site_id=active_site.id,
            operator_id=operator_user.id,
            assigned_by=admin_user.id,
            is_active=True,
        )
        db.add(assignment)
        db.flush()

        site_entry = _log(db, actor_id=admin_user.id, action="SITE_UPDATED",
                          entity_type="site", entity_id=active_site.id)

        # Operator can see it while assigned.
        body = _get_all(client, _token_for(operator_user))
        assert site_entry.id in {i["id"] for i in body["items"]}, (
            "Operator must see site entry while actively assigned"
        )

        # End the assignment.
        assignment.is_active = False
        assignment.ended_at = datetime.now(timezone.utc)
        db.flush()

        # Operator no longer sees the site-entity entry.
        body_after = _get_all(client, _token_for(operator_user))
        assert site_entry.id not in {i["id"] for i in body_after["items"]}, (
            "Operator must NOT see site entry after assignment ends"
        )

    def test_operator_retains_own_expense_visibility_after_assignment_ends(
            self, client, db, admin_user, operator_user,
            site_type, active_site, supplier, category):
        _ = site_type
        """
        Even after an assignment ends, expense-entity entries for expenses
        the operator created must remain visible (own expense ownership
        does not depend on active assignment).
        """
        from app.models import SiteAssignment
        from datetime import datetime, timezone

        assignment = SiteAssignment(
            site_id=active_site.id,
            operator_id=operator_user.id,
            assigned_by=admin_user.id,
            is_active=True,
        )
        db.add(assignment)
        db.flush()

        own_exp = _make_expense(db, active_site, supplier, category,
                                operator_user.id, "EXP-SCOPE-01")
        exp_entry = _log(db, actor_id=admin_user.id, action="EXPENSE_APPROVED",
                         entity_type="expense", entity_id=own_exp.id)

        # End the assignment.
        assignment.is_active = False
        assignment.ended_at = datetime.now(timezone.utc)
        db.flush()

        body = _get_all(client, _token_for(operator_user))
        assert exp_entry.id in {i["id"] for i in body["items"]}, (
            "Operator must still see own expense entries after assignment ends"
        )


# ── Sort ascending ────────────────────────────────────────────────────────────

class TestSortAscending:
    def test_sort_by_created_at_asc(self, client, admin_token, db, admin_user):
        from datetime import datetime, timezone
        older = _log(db, actor_id=admin_user.id, action="A_ASC_1", entity_type="site",
                     entity_id=1, created_at=datetime(2024, 1, 1, tzinfo=timezone.utc))
        newer = _log(db, actor_id=admin_user.id, action="A_ASC_2", entity_type="site",
                     entity_id=1, created_at=datetime(2024, 2, 1, tzinfo=timezone.utc))
        body = _get_all(client, admin_token, sort="created_at", order="asc")
        ids = [i["id"] for i in body["items"]]
        assert ids.index(older.id) < ids.index(newer.id), (
            "Ascending sort must put the older entry before the newer one"
        )
