from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.dependencies import CurrentUser
from app.models import Attachment, Expense

router = APIRouter(prefix="/api/v1", tags=["Attachments"])

UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"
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
