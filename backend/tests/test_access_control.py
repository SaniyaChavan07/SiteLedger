"""
Access-control tests.

Covers the core invariant for every protected endpoint:
  No Authorization header → HTTP 401

Admin-only endpoints exercised:
  - GET  /api/v1/users          (list users)
  - POST /api/v1/users          (create user)
  - POST /api/v1/suppliers      (create supplier)
  - GET  /api/v1/sites          (requires authentication)
"""

import pytest
from fastapi.testclient import TestClient


ALL_PROTECTED_ENDPOINTS = [
    ("GET",  "/api/v1/sites"),
    ("GET",  "/api/v1/users"),
    ("POST", "/api/v1/users"),
    ("POST", "/api/v1/suppliers"),
]


def _call(client: TestClient, method: str, path: str, headers: dict | None = None):
    return client.request(method, path, headers=headers or {})


class TestUnauthenticatedReturns401:
    """Every protected endpoint must reject requests that carry no token."""

    @pytest.mark.parametrize("method,path", ALL_PROTECTED_ENDPOINTS)
    def test_unauthenticated_returns_401(
        self,
        client: TestClient,
        method: str,
        path: str,
    ):
        response = _call(client, method, path)
        assert response.status_code == 401, (
            f"{method} {path} returned {response.status_code}, expected 401"
        )
