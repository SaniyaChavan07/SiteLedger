import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.dependencies import CurrentUser
from app.models import Attachment, Expense, SiteAssignment, UserRole
from app.schemas.expenses import AttachmentOut

router = APIRouter(prefix="/api/v1", tags=["Attachments"])

UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

MAX_FILE_BYTES = 5 * 1024 * 1024  # 5 MB
MIME_BY_EXT = {
    ".pdf": "application/pdf",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
}
ALLOWED_EXT = set(MIME_BY_EXT)


@router.post(
    "/expenses/{expense_id}/attachments",
    response_model=AttachmentOut,
    status_code=status.HTTP_201_CREATED,
)
async def upload_attachment(
    expense_id: int,
    file: UploadFile,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")

    # Operators can only attach to their own expenses on assigned sites
    if current_user.role == UserRole.SITE_OPERATOR:
        if expense.created_by != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")
        assignment = (
            db.query(SiteAssignment)
            .filter(
                SiteAssignment.site_id == expense.site_id,
                SiteAssignment.operator_id == current_user.id,
                SiteAssignment.is_active.is_(True),
            )
            .first()
        )
        if assignment is None:
            raise HTTPException(status_code=403, detail="Not assigned to this site")

    # Validate extension
    original_name = file.filename or "upload"
    ext = Path(original_name).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise HTTPException(
            status_code=400,
            detail=f"File type not allowed. Allowed: {', '.join(ALLOWED_EXT)}",
        )

    # Read and size-check
    content = await file.read()
    if len(content) > MAX_FILE_BYTES:
        raise HTTPException(status_code=400, detail="File exceeds 5 MB limit")
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="File is empty")

    # Validate MIME from content-type header (best-effort)
    mime = file.content_type or ""
    if mime and mime != MIME_BY_EXT[ext]:
        raise HTTPException(
            status_code=400,
            detail="File content type does not match file extension",
        )

    # Generate a safe storage name — never use the original filename as path
    storage_name = f"{uuid.uuid4().hex}{ext}"
    storage_path = UPLOAD_DIR / storage_name

    # Write file; clean up on DB failure
    storage_path.write_bytes(content)
    try:
        attachment = Attachment(
            expense_id=expense_id,
            uploaded_by=current_user.id,
            original_filename=original_name,
            storage_filename=storage_name,
            mime_type=mime or None,
            file_size_bytes=len(content),
        )
        db.add(attachment)
        db.commit()
        db.refresh(attachment)
    except Exception:
        storage_path.unlink(missing_ok=True)
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to save attachment record")

    return attachment


@router.get("/attachments/{attachment_id}/download")
def download_attachment(
    attachment_id: int,
    current_user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
):
    attachment = db.get(Attachment, attachment_id)
    if attachment is None:
        raise HTTPException(status_code=404, detail="Attachment not found")

    expense = db.get(Expense, attachment.expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not found")

    # Operators can only download attachments on their own expenses
    if current_user.role == UserRole.SITE_OPERATOR:
        if expense.created_by != current_user.id:
            raise HTTPException(status_code=403, detail="Access denied")

    # Path-traversal protection: resolve and confirm it's inside UPLOAD_DIR
    storage_path = (UPLOAD_DIR / attachment.storage_filename).resolve()
    if not str(storage_path).startswith(str(UPLOAD_DIR.resolve())):
        raise HTTPException(status_code=400, detail="Invalid file path")

    if not storage_path.exists():
        raise HTTPException(status_code=404, detail="File not found on disk")

    return FileResponse(
        path=str(storage_path),
        filename=attachment.original_filename,
        media_type=attachment.mime_type or "application/octet-stream",
    )
