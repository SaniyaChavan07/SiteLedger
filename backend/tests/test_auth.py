"""
Authentication and authorization tests for SiteLedger.

Coverage:
- Password hashing and verification
- Successful login
- Wrong password / unknown email
- Inactive user login
- Valid JWT decode
- Invalid / expired JWT
- Missing token
- GET /me response (no password_hash)
- Admin-only role enforcement
- Operator-only role enforcement
- Site assignment authorization
- Ended assignment denial
- Deactivated site / operator behavior
- Forged role claim does not grant Admin access
"""
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from app.models import SiteAssignment
from app.core.config import settings
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


# ═══════════════════════════════════════════════════════════════════════════════
# 1. Password hashing
# ═══════════════════════════════════════════════════════════════════════════════

class TestPasswordHashing:
    def test_hash_is_not_plain_text(self):
        h = hash_password("Secret@123")
        assert h != "Secret@123"
        assert h.startswith("$argon2")

    def test_correct_password_verifies(self):
        h = hash_password("Secret@123")
        assert verify_password("Secret@123", h) is True

    def test_wrong_password_fails(self):
        h = hash_password("Secret@123")
        assert verify_password("Wrong@123", h) is False

    def test_two_hashes_of_same_password_differ(self):
        # Argon2 uses a random salt each time
        assert hash_password("Same@123") != hash_password("Same@123")


# ═══════════════════════════════════════════════════════════════════════════════
# 2. JWT helpers
# ═══════════════════════════════════════════════════════════════════════════════

class TestJWT:
    def test_create_and_decode_roundtrip(self):
        token, _ = create_access_token(42)
        assert decode_access_token(token) == 42

    def test_expires_at_is_in_the_future(self):
        assert create_access_token(1)[1] > datetime.now(timezone.utc)

    def test_invalid_signature_raises(self):
        token, _ = create_access_token(1)
        with pytest.raises(jwt.PyJWTError):
            decode_access_token(token + "tampered")

    def test_expired_token_raises(self):
        now = datetime.now(timezone.utc)
        payload = {"sub": "1", "iat": now, "exp": now - timedelta(seconds=1)}
        expired = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
        with pytest.raises(jwt.PyJWTError):
            decode_access_token(expired)

    def test_token_with_no_sub_raises(self):
        now = datetime.now(timezone.utc)
        payload = {"iat": now, "exp": now + timedelta(minutes=5)}
        token = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
        with pytest.raises(jwt.PyJWTError):
            decode_access_token(token)

    def test_forged_role_in_token_is_ignored(self, client, operator_user, operator_token):
        """
        A token carrying role=ADMIN must NOT grant admin access.
        Role is always re-read from the database.
        """
        _ = operator_token
        # Forge a token with role=ADMIN but operator's user id
        now = datetime.now(timezone.utc)
        payload = {
            "sub": str(operator_user.id),
            "role": "ADMIN",          # forged claim
            "iat": now,
            "exp": now + timedelta(minutes=30),
        }
        forged = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)

        # /me will succeed (valid signature, valid user) but role comes from DB
        resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {forged}"})
        assert resp.status_code == 200
        assert resp.json()["role"] == "SITE_OPERATOR"   # DB role, not forged claim


# ═══════════════════════════════════════════════════════════════════════════════
# 3. POST /api/v1/auth/login
# ═══════════════════════════════════════════════════════════════════════════════

class TestLogin:
    def test_successful_login_returns_token(self, client, admin_user):
        _ = admin_user
        resp = client.post("/api/v1/auth/login", json={
            "email": "admin@test.example.com",
            "password": "Admin@123",
        })
        assert resp.status_code == 200
        body = resp.json()
        assert "access_token" in body
        assert body["token_type"] == "bearer"
        assert "expires_at" in body

    def test_login_normalises_email_case(self, client, admin_user):
        _ = admin_user
        resp = client.post("/api/v1/auth/login", json={
            "email": "ADMIN@TEST.EXAMPLE.COM",
            "password": "Admin@123",
        })
        assert resp.status_code == 200

    def test_wrong_password_returns_401(self, client, admin_user):
        _ = admin_user
        resp = client.post("/api/v1/auth/login", json={
            "email": "admin@test.example.com",
            "password": "WrongPassword",
        })
        assert resp.status_code == 401
        # Must not reveal whether the account exists
        assert resp.json()["detail"] == "Invalid credentials"

    def test_unknown_email_returns_401(self, client):
        resp = client.post("/api/v1/auth/login", json={
            "email": "nobody@test.example.com",
            "password": "Whatever@123",
        })
        assert resp.status_code == 401
        assert resp.json()["detail"] == "Invalid credentials"

    def test_unknown_email_same_error_as_wrong_password(self, client, admin_user):
        _ = admin_user
        """Both cases must return identical error messages (no account enumeration)."""
        r1 = client.post("/api/v1/auth/login", json={"email": "nobody@test.example.com", "password": "x"})
        r2 = client.post("/api/v1/auth/login", json={"email": "admin@test.example.com", "password": "x"})
        assert r1.json()["detail"] == r2.json()["detail"]

    def test_inactive_user_returns_401(self, client, inactive_user):
        _ = inactive_user
        resp = client.post("/api/v1/auth/login", json={
            "email": "inactive@test.example.com",
            "password": "Inactive@123",
        })
        assert resp.status_code == 401
        assert resp.json()["detail"] == "Account is disabled"

    def test_password_hash_not_in_login_response(self, client, admin_user):
        _ = admin_user
        resp = client.post("/api/v1/auth/login", json={
            "email": "admin@test.example.com",
            "password": "Admin@123",
        })
        assert "password" not in str(resp.json())
        assert "hash" not in str(resp.json())


# ═══════════════════════════════════════════════════════════════════════════════
# 4. GET /api/v1/auth/me
# ═══════════════════════════════════════════════════════════════════════════════

class TestMe:
    def test_me_returns_user_profile(self, client, admin_user, admin_token):
        resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {admin_token}"})
        assert resp.status_code == 200
        body = resp.json()
        assert body["id"] == admin_user.id
        assert body["email"] == "admin@test.example.com"
        assert body["role"] == "ADMIN"
        assert body["is_active"] is True

    def test_me_never_returns_password_hash(self, client, admin_user, admin_token):
        _ = admin_user
        resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {admin_token}"})
        body = resp.json()
        assert "password_hash" not in body
        assert "password" not in body

    def test_me_without_token_returns_401(self, client):
        # FastAPI HTTPBearer returns 401 when Authorization header is absent
        resp = client.get("/api/v1/auth/me")
        assert resp.status_code == 401

    def test_me_with_invalid_token_returns_401(self, client):
        resp = client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not.a.real.token"})
        assert resp.status_code == 401

    def test_me_with_expired_token_returns_401(self, client, admin_user):
        _ = admin_user
        now = datetime.now(timezone.utc)
        payload = {"sub": str(admin_user.id), "iat": now, "exp": now - timedelta(seconds=1)}
        expired = jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)
        resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired}"})
        assert resp.status_code == 401

    def test_me_deactivated_user_token_rejected(self, client, inactive_user):
        """A valid JWT for a deactivated user must be rejected."""
        token, _ = create_access_token(inactive_user.id)
        resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 401


# ═══════════════════════════════════════════════════════════════════════════════
# 5. Role authorization
# ═══════════════════════════════════════════════════════════════════════════════

class TestRoleAuthorization:
    """
    Use /api/v1/auth/me as a proxy — it only requires authentication.
    Role-specific guards are tested via the dependency functions directly
    and via a lightweight test route registered below.
    """

    def test_admin_token_accepted_on_me(self, client, admin_user, admin_token):
        _ = admin_user
        resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {admin_token}"})
        assert resp.status_code == 200
        assert resp.json()["role"] == "ADMIN"

    def test_operator_token_accepted_on_me(self, client, operator_user, operator_token):
        _ = (operator_user, operator_token)
        resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {operator_token}"})
        assert resp.status_code == 200
        assert resp.json()["role"] == "SITE_OPERATOR"

    def test_require_admin_rejects_operator(self, operator_user):
        from fastapi import HTTPException
        from app.dependencies import require_admin
        with pytest.raises(HTTPException) as exc_info:
            require_admin(operator_user)
        assert exc_info.value.status_code == 403

    def test_require_admin_accepts_admin(self, admin_user):
        from app.dependencies import require_admin
        result = require_admin(admin_user)
        assert result is admin_user

    def test_require_operator_rejects_admin(self, admin_user):
        from fastapi import HTTPException
        from app.dependencies import require_operator
        with pytest.raises(HTTPException) as exc_info:
            require_operator(admin_user)
        assert exc_info.value.status_code == 403

    def test_require_operator_accepts_operator(self, operator_user):
        from app.dependencies import require_operator
        result = require_operator(operator_user)
        assert result is operator_user


# ═══════════════════════════════════════════════════════════════════════════════
# 6. Site assignment authorization
# ═══════════════════════════════════════════════════════════════════════════════

class TestSiteAssignmentAuthorization:
    def test_admin_can_access_active_site(self, db, admin_user, active_site):
        from app.dependencies import check_site_access
        site = check_site_access(active_site.id, admin_user, db)
        assert site.id == active_site.id

    def test_admin_can_access_inactive_site(self, db, admin_user, inactive_site):
        """Admin sees inactive sites for historical records."""
        from app.dependencies import check_site_access
        site = check_site_access(inactive_site.id, admin_user, db)
        assert site.id == inactive_site.id

    def test_operator_with_active_assignment_can_access(
        self, db, operator_user, active_site, active_assignment
    ):
        _ = active_assignment
        from app.dependencies import check_site_access
        site = check_site_access(active_site.id, operator_user, db)
        assert site.id == active_site.id

    def test_operator_without_assignment_denied(self, db, operator_user, active_site):
        from fastapi import HTTPException
        from app.dependencies import check_site_access
        with pytest.raises(HTTPException) as exc_info:
            check_site_access(active_site.id, operator_user, db)
        assert exc_info.value.status_code == 403

    def test_operator_with_ended_assignment_denied(
        self, db, operator_user, active_site, ended_assignment
    ):
        _ = ended_assignment
        """An ended (historical) assignment must not grant access."""
        from fastapi import HTTPException
        from app.dependencies import check_site_access
        with pytest.raises(HTTPException) as exc_info:
            check_site_access(active_site.id, operator_user, db)
        assert exc_info.value.status_code == 403

    def test_operator_denied_on_inactive_site(
        self, db, operator_user, admin_user, inactive_site, site_type
    ):
        _ = (admin_user, site_type)
        """Operator cannot access a deactivated site even with an active assignment."""
        from fastapi import HTTPException
        from app.dependencies import check_site_access
        # Give operator an active assignment to the inactive site
        assignment = SiteAssignment(
            site_id=inactive_site.id,
            operator_id=operator_user.id,
            assigned_by=admin_user.id,
            is_active=True,
            ended_at=None,
        )
        db.add(assignment)
        db.flush()
        with pytest.raises(HTTPException) as exc_info:
            check_site_access(inactive_site.id, operator_user, db)
        assert exc_info.value.status_code == 403

    def test_nonexistent_site_returns_404(self, db, admin_user):
        from fastapi import HTTPException
        from app.dependencies import check_site_access
        with pytest.raises(HTTPException) as exc_info:
            check_site_access(999999, admin_user, db)
        assert exc_info.value.status_code == 404
