"""
Shared pytest fixtures for backend tests.

Database strategy:
- Uses TEST_DATABASE_URL from .env (a separate test database).
- Creates all tables before the session, drops them after.
- Each test runs inside a transaction that is rolled back, keeping tests isolated.
- FastAPI's get_db dependency is overridden to use the same transactional session.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

from app.core.config import settings
from app.core.security import create_access_token, hash_password
from app.db.session import Base, get_db
from app.main import app
from app.models.user import User, UserRole


# ---------------------------------------------------------------------------
# Engine / session factory pointing at the TEST database
# ---------------------------------------------------------------------------

_test_engine = create_engine(
    settings.test_database_url,
    pool_pre_ping=True,
)
_TestSessionLocal = sessionmaker(bind=_test_engine, autoflush=False, autocommit=False)


# ---------------------------------------------------------------------------
# Session-scoped table lifecycle
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session", autouse=True)
def _create_tables():
    """Create all tables once for the whole test session, then drop them."""
    Base.metadata.create_all(bind=_test_engine)
    yield
    Base.metadata.drop_all(bind=_test_engine)


# ---------------------------------------------------------------------------
# Per-test transactional isolation
# ---------------------------------------------------------------------------

@pytest.fixture()
def db() -> Session:
    """
    Yield a database session wrapped in a transaction that is rolled back
    after each test, so tests cannot pollute each other.
    """
    connection = _test_engine.connect()
    transaction = connection.begin()
    session = _TestSessionLocal(bind=connection)
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


# ---------------------------------------------------------------------------
# TestClient with overridden get_db
# ---------------------------------------------------------------------------

@pytest.fixture()
def client(db: Session) -> TestClient:
    """
    Return a synchronous TestClient whose database session is the same
    transactional session used by the test, so DB writes made through
    the API are visible to the test and are rolled back afterwards.
    """
    def _override_get_db():
        try:
            yield db
        finally:
            pass  # session lifecycle is managed by the db fixture

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.pop(get_db, None)


# ---------------------------------------------------------------------------
# User helpers
# ---------------------------------------------------------------------------

def make_user(db: Session, *, email: str, role: UserRole) -> User:
    """Insert and return a user with a known password."""
    user = User(
        full_name="Test User",
        email=email,
        password_hash=hash_password("Test1234!"),
        role=role,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def auth_header(user: User) -> dict:
    """Return an Authorization header dict for the given user."""
    token, _ = create_access_token(user.id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def admin_user(db: Session) -> User:
    return make_user(db, email="admin@test.local", role=UserRole.ADMIN)


@pytest.fixture()
def operator_user(db: Session) -> User:
    return make_user(db, email="operator@test.local", role=UserRole.SITE_OPERATOR)
