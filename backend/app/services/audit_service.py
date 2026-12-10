"""
Audit trail service.

`log()` adds an AuditLog row on the CALLER's session and never commits:
the audit entry commits (or rolls back) in the same transaction as the
business action it describes. Routers call `db.commit()` as usual.

Sanitization: metadata may only carry safe context (IDs, names, statuses,
Decimals). Keys or values that could hold secrets, tokens, payment
credentials, or invoice bytes are stripped before persistence.
"""

from decimal import Decimal
from typing import Any, Iterable, Mapping

from sqlalchemy.orm import Session

from app.models import AuditLog

# ── Action name constants ─────────────────────────────────────────────────────
# Central list of every action the audit trail records. Routers import
# these constants instead of hand-writing strings.

USER_CREATED = "USER_CREATED"
USER_DEACTIVATED = "USER_DEACTIVATED"
USER_REACTIVATED = "USER_REACTIVATED"

SITE_CREATED = "SITE_CREATED"
SITE_UPDATED = "SITE_UPDATED"
SITE_DEACTIVATED = "SITE_DEACTIVATED"

OPERATOR_ASSIGNED = "OPERATOR_ASSIGNED"
ASSIGNMENT_ENDED = "ASSIGNMENT_ENDED"

SUPPLIER_CREATED = "SUPPLIER_CREATED"
SUPPLIER_UPDATED = "SUPPLIER_UPDATED"

CATEGORY_CREATED = "CATEGORY_CREATED"
CATEGORY_UPDATED = "CATEGORY_UPDATED"
CATEGORY_DELETED = "CATEGORY_DELETED"

BUDGET_CREATED = "BUDGET_CREATED"
BUDGET_UPDATED = "BUDGET_UPDATED"

EXPENSE_CREATED = "EXPENSE_CREATED"
EXPENSE_UPDATED = "EXPENSE_UPDATED"
INVOICE_UPLOADED = "INVOICE_UPLOADED"

EXPENSE_SUBMITTED = "EXPENSE_SUBMITTED"
EXPENSE_RETURNED = "EXPENSE_RETURNED"
EXPENSE_APPROVED = "EXPENSE_APPROVED"
EXPENSE_REJECTED = "EXPENSE_REJECTED"
EXPENSE_RESUBMITTED = "EXPENSE_RESUBMITTED"

PAYMENT_RECORDED = "PAYMENT_RECORDED"

# Substrings that mark a metadata key as sensitive (case-insensitive).
_SENSITIVE_KEY_PARTS = (
    "password",
    "passwd",
    "secret",
    "token",
    "credential",
    "api_key",
    "apikey",
    "private",
    "hash",          # password_hash, token_hash, ...
    "card",
    "cvv",
    "pan",
    "iban",
    "account_no",
    "invoice_file",
    "invoice_byte",
    "invoice_bytes",
    "file_content",
    "content",
    "blob",
    "bytes",
    "payload",
)

# Value types allowed in sanitized metadata.
_SAFE_VALUE_TYPES = (str, int, bool, float, Decimal)


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(part in lowered for part in _SENSITIVE_KEY_PARTS)


def _sanitize_metadata(metadata: Mapping[str, Any] | None) -> dict[str, Any] | None:
    """
    Strip sensitive keys and non-representable values, keeping only
    IDs / names / statuses / Decimals (and shallow lists thereof).
    Returns None when nothing safe remains.
    """
    if not metadata:
        return None

    clean: dict[str, Any] = {}
    for key, value in metadata.items():
        if not isinstance(key, str) or _is_sensitive_key(key):
            continue
        if isinstance(value, _SAFE_VALUE_TYPES):
            clean[key] = str(value) if isinstance(value, Decimal) else value
        elif isinstance(value, (list, tuple)):
            safe_items = [
                str(v) if isinstance(v, Decimal) else v
                for v in value
                if isinstance(v, _SAFE_VALUE_TYPES)
            ]
            if safe_items:
                clean[key] = safe_items
    return clean or None


def log(
    db: Session,
    *,
    actor_user_id: int,
    action: str,
    entity_type: str,
    entity_id: Any,
    description: str,
    metadata: Mapping[str, Any] | None = None,
) -> AuditLog:
    """
    Add one AuditLog row on the caller's session — NO commit.

    The entry joins the caller's transaction, so it persists exactly
    when the business action persists and rolls back with it.
    Sensitive metadata keys/values are stripped (never persisted).
    """
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        description=description[:500],
        metadata_json=_sanitize_metadata(metadata),
    )
    db.add(entry)
    db.flush()  # assign id / defaults; transaction still owned by caller
    return entry


def log_many(db: Session, entries: Iterable[dict[str, Any]]) -> list[AuditLog]:
    """
    Add several AuditLog rows in one go — NO commit.

    Each item is a kwargs dict for `log()` (with `metadata` optional).
    Returns the created AuditLog objects in input order.
    """
    return [log(db, **entry) for entry in entries]
