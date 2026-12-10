"""
Task 3.2 — GET /api/v1/users/{user_id} (admin detail) and
GET /api/v1/assignments (admin global paginated history).
"""
from datetime import datetime, timezone

import pytest

from app.models import Site, SiteAssignment


@pytest.fixture()
def second_site(db, site_type) -> Site:
    site = Site(
        name="Second Test Site",
        site_code="SEC-001",
        site_type_id=site_type.id,
        is_active=True,
    )
    db.add(site)
    db.flush()
    return site


def _mk_assignment(db, site, operator, admin, *, is_active, assigned_at, ended_at=None):
    a = SiteAssignment(
        site_id=site.id,
        operator_id=operator.id,
        assigned_by=admin.id,
        is_active=is_active,
        ended_at=ended_at,
        assigned_at=assigned_at,
    )
    db.add(a)
    db.flush()
    return a


@pytest.fixture()
def seeded_assignments(db, active_site, second_site, operator_user, admin_user):
    """1 active + 2 ended assignments across 2 sites for the operator."""
    active = _mk_assignment(
        db, active_site, operator_user, admin_user,
        is_active=True,
        assigned_at=datetime(2024, 6, 15, tzinfo=timezone.utc),
    )
    old1 = _mk_assignment(
        db, active_site, operator_user, admin_user,
        is_active=False,
        assigned_at=datetime(2024, 1, 10, tzinfo=timezone.utc),
        ended_at=datetime(2024, 3, 1, tzinfo=timezone.utc),
    )
    old2 = _mk_assignment(
        db, second_site, operator_user, admin_user,
        is_active=False,
        assigned_at=datetime(2024, 2, 5, tzinfo=timezone.utc),
        ended_at=datetime(2024, 4, 1, tzinfo=timezone.utc),
    )
    return {"active": active, "old1": old1, "old2": old2}


# ── GET /api/v1/users/{user_id} ───────────────────────────────────────────────

class TestUserDetail:
    def test_returns_current_and_history(self, client, admin_token, operator_user, seeded_assignments):
        resp = client.get(
            f"/api/v1/users/{operator_user.id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["id"] == operator_user.id
        assert body["email"] == operator_user.email
        assert body["full_name"] == "Test Operator"
        assert body["role"] == "SITE_OPERATOR"

        current = body["current_assignments"]
        assert len(current) == 1
        assert current[0]["is_active"] is True
        assert current[0]["id"] == seeded_assignments["active"].id
        assert current[0]["site_name"] == "Active Test Site"
        assert current[0]["operator_name"] == "Test Operator"

        history = body["assignment_history"]
        assert len(history) == 3
        # ordered by assigned_at desc
        dates = [h["assigned_at"] for h in history]
        assert dates == sorted(dates, reverse=True)
        assert {h["id"] for h in history} == {
            seeded_assignments["active"].id,
            seeded_assignments["old1"].id,
            seeded_assignments["old2"].id,
        }

    def test_user_with_no_assignments(self, client, admin_token, second_operator):
        resp = client.get(
            f"/api/v1/users/{second_operator.id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        assert resp.json()["current_assignments"] == []
        assert resp.json()["assignment_history"] == []

    def test_404_unknown_user(self, client, admin_token):
        resp = client.get(
            "/api/v1/users/999999",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 404

    def test_operator_forbidden(self, client, operator_token, operator_user):
        resp = client.get(
            f"/api/v1/users/{operator_user.id}",
            headers={"Authorization": f"Bearer {operator_token}"},
        )
        assert resp.status_code == 403

    def test_unauthenticated(self, client, operator_user):
        resp = client.get(f"/api/v1/users/{operator_user.id}")
        assert resp.status_code in (401, 403)


# ── GET /api/v1/assignments ──────────────────────────────────────────────────

class TestGlobalAssignments:
    def test_pagination_metadata(self, client, admin_token, seeded_assignments):
        _ = seeded_assignments
        resp = client.get(
            "/api/v1/assignments",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 200
        body = resp.json()
        assert body["total"] == 3
        assert body["page"] == 1
        assert body["page_size"] == 10
        assert body["total_pages"] == 1
        assert len(body["items"]) == 3
        for item in body["items"]:
            assert item["site_name"] in ("Active Test Site", "Second Test Site")
            assert item["operator_name"] == "Test Operator"

    def test_page_size_2_yields_two_pages(self, client, admin_token, seeded_assignments):
        p1 = client.get(
            "/api/v1/assignments?page=1&page_size=2",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).json()
        p2 = client.get(
            "/api/v1/assignments?page=2&page_size=2",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).json()
        assert p1["total"] == 3
        assert p1["total_pages"] == 2
        assert len(p1["items"]) == 2
        assert len(p2["items"]) == 1
        ids_p1 = {i["id"] for i in p1["items"]}
        ids_p2 = {i["id"] for i in p2["items"]}
        assert not (ids_p1 & ids_p2)
        assert ids_p1 | ids_p2 == {
            seeded_assignments["active"].id,
            seeded_assignments["old1"].id,
            seeded_assignments["old2"].id,
        }

    def test_filter_site_id(self, client, admin_token, seeded_assignments, active_site):
        _ = seeded_assignments
        body = client.get(
            f"/api/v1/assignments?site_id={active_site.id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).json()
        assert body["total"] == 2
        assert all(i["site_id"] == active_site.id for i in body["items"])

    def test_filter_operator_id(self, client, admin_token, seeded_assignments, operator_user, second_operator):
        _ = seeded_assignments
        body = client.get(
            f"/api/v1/assignments?operator_id={operator_user.id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).json()
        assert body["total"] == 3
        # second operator has none
        empty = client.get(
            f"/api/v1/assignments?operator_id={second_operator.id}",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).json()
        assert empty["total"] == 0
        assert empty["items"] == []

    def test_filter_is_active_true(self, client, admin_token, seeded_assignments):
        body = client.get(
            "/api/v1/assignments?is_active=true",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).json()
        assert body["total"] == 1
        assert body["items"][0]["id"] == seeded_assignments["active"].id
        assert body["items"][0]["ended_at"] is None

    def test_filter_is_active_false(self, client, admin_token, seeded_assignments):
        _ = seeded_assignments
        body = client.get(
            "/api/v1/assignments?is_active=false",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).json()
        assert body["total"] == 2
        assert all(i["is_active"] is False for i in body["items"])

    def test_filter_date_from(self, client, admin_token, seeded_assignments):
        body = client.get(
            "/api/v1/assignments?date_from=2024-02-01",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).json()
        assert body["total"] == 2
        assert {i["id"] for i in body["items"]} == {
            seeded_assignments["active"].id,
            seeded_assignments["old2"].id,
        }

    def test_filter_date_to(self, client, admin_token, seeded_assignments):
        body = client.get(
            "/api/v1/assignments?date_to=2024-01-31",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).json()
        assert body["total"] == 1
        assert body["items"][0]["id"] == seeded_assignments["old1"].id

    def test_filter_combined(self, client, admin_token, seeded_assignments, active_site):
        body = client.get(
            f"/api/v1/assignments?site_id={active_site.id}&is_active=false&date_from=2024-01-01",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).json()
        assert body["total"] == 1
        assert body["items"][0]["id"] == seeded_assignments["old1"].id

    def test_sort_assigned_at_desc(self, client, admin_token, seeded_assignments):
        _ = seeded_assignments
        body = client.get(
            "/api/v1/assignments?sort=assigned_at&order=desc",
            headers={"Authorization": f"Bearer {admin_token}"},
        ).json()
        dates = [i["assigned_at"] for i in body["items"]]
        assert dates == sorted(dates, reverse=True)

    def test_sort_unknown_field_rejected(self, client, admin_token, seeded_assignments):
        _ = seeded_assignments
        resp = client.get(
            "/api/v1/assignments?sort=bogus",
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        assert resp.status_code == 400
        assert "not sortable" in resp.json()["detail"]

    def test_operator_forbidden(self, client, operator_token):
        resp = client.get(
            "/api/v1/assignments",
            headers={"Authorization": f"Bearer {operator_token}"},
        )
        assert resp.status_code == 403

    def test_unauthenticated(self, client):
        resp = client.get("/api/v1/assignments")
        assert resp.status_code in (401, 403)
