from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from pwdlib.exceptions import UnknownHashError

from app.core.security import create_access_token, hash_password, verify_password

# Pre-hashed dummy used when the email is not found, so we always run
# the full Argon2 verification and avoid timing-based account enumeration.
_DUMMY_HASH = hash_password("__dummy_constant_siteledger__")
from app.db.session import get_db
from app.dependencies import CurrentUser
from app.models import User, UserRole
from app.schemas.auth import LoginRequest, TokenResponse, UserResponse

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """
    Authenticate with email + password.
    Returns an access token on success.
    Uses a single generic error for wrong email OR wrong password
    to avoid leaking whether an account exists.
    """
    user: User | None = (
        db.query(User).filter(User.email == payload.email).first()
    )

    # Always run Argon2 verification (even for unknown emails) to prevent
    # timing-based account enumeration.
    candidate_hash = user.password_hash if user else _DUMMY_HASH
    try:
        password_ok = verify_password(payload.password, candidate_hash)
    except UnknownHashError:
        password_ok = False

    if not password_ok or user is None or user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is disabled",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token, expires_at = create_access_token(user.id)
    return TokenResponse(access_token=token, expires_at=expires_at)


@router.get("/me", response_model=UserResponse)
def me(current_user: CurrentUser):
    """Return the authenticated user's profile. Never returns password_hash."""
    return current_user
