"""
Development-only CLI to create the initial Admin user.

Usage:
    python create_admin.py

Refuses to run when APP_ENV != development.
Never hardcodes credentials — prompts interactively with hidden password input.
"""

import getpass
import sys

from app.core.config import settings

if settings.app_env != "development":
    print("ERROR: create_admin.py may only run in development (APP_ENV=development).")
    sys.exit(1)

from sqlalchemy.orm import Session
from app.db.session import engine
from app.core.security import hash_password
from app.models import User, UserRole

print("=== SiteLedger — Create Admin (development only) ===")

email = input("Admin email: ").strip().lower()
if not email:
    print("ERROR: Email cannot be empty.")
    sys.exit(1)

password = getpass.getpass("Password: ")
confirm  = getpass.getpass("Confirm password: ")

if password != confirm:
    print("ERROR: Passwords do not match.")
    sys.exit(1)

if len(password) < 8:
    print("ERROR: Password must be at least 8 characters.")
    sys.exit(1)

full_name = input("Full name: ").strip()
if not full_name:
    print("ERROR: Full name cannot be empty.")
    sys.exit(1)

with Session(engine) as db:
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        print(f"ERROR: An account with email '{email}' already exists.")
        sys.exit(1)

    user = User(
        full_name=full_name,
        email=email,
        password_hash=hash_password(password),
        role=UserRole.ADMIN,
        is_active=True,
    )
    db.add(user)
    db.commit()
    print(f"Admin account created: {email} (id={user.id})")
