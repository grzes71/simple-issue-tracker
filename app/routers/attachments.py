import mimetypes
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, status, Response
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.attachment import Attachment
from app.models.user import User
from app.services.attachment_service import AttachmentService, AttachmentServiceException
from app.services.storage_service import StorageService, StorageException
from app.routers.deps import get_current_active_user, verify_csrf_dependency

router = APIRouter(prefix="/attachments", tags=["attachments"])

# Served with every file: no MIME sniffing, and a sandbox so that even a file
# rendered by the browser cannot run scripts in the context of our origin.
FILE_SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Content-Security-Policy": "sandbox; default-src 'none'; img-src 'self'; style-src 'unsafe-inline'",
}


async def _get_viewable_attachment(db: AsyncSession, attachment_id: int, user: User) -> Attachment:
    attachment = await AttachmentService.get_by_id(db, attachment_id)
    if not attachment:
        raise HTTPException(status_code=404, detail="Załącznik nie został odnaleziony.")
    if not AttachmentService.can_view(user, attachment):
        raise HTTPException(status_code=403, detail="Brak uprawnień do tego pliku.")
    return attachment


def _resolve_path(relative_path: str) -> Path:
    try:
        abs_path = StorageService.get_absolute_path(relative_path)
    except StorageException:
        raise HTTPException(status_code=404, detail="Fizyczny plik nie został odnaleziony na dysku.")
    if not abs_path.is_file():
        raise HTTPException(status_code=404, detail="Fizyczny plik nie został odnaleziony na dysku.")
    return abs_path


def _file_headers(content_type: str) -> dict:
    if content_type == "application/pdf":
        # Browsers' built-in PDF viewers refuse to run under a CSP sandbox;
        # PDF scripts run inside the viewer, not in our origin.
        return {"X-Content-Type-Options": "nosniff"}
    return FILE_SECURITY_HEADERS


def _safe_content_type(attachment: Attachment) -> str:
    # Re-derive from the file name instead of trusting the stored value,
    # which older uploads took from the (untrusted) client.
    return mimetypes.guess_type(attachment.original_filename)[0] or "application/octet-stream"


@router.get("/{attachment_id}/download")
async def download_attachment(
    attachment_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    attachment = await _get_viewable_attachment(db, attachment_id, current_user)
    abs_path = _resolve_path(attachment.storage_path)
    return FileResponse(
        path=str(abs_path),
        filename=attachment.original_filename,
        media_type=_safe_content_type(attachment),
        content_disposition_type="attachment",
        headers=FILE_SECURITY_HEADERS,
    )


@router.get("/{attachment_id}/thumbnail")
async def get_attachment_thumbnail(
    attachment_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    attachment = await _get_viewable_attachment(db, attachment_id, current_user)
    if not attachment.is_image or not attachment.thumbnail_path:
        raise HTTPException(status_code=404, detail="Załącznik nie posiada miniatury.")

    abs_path = _resolve_path(attachment.thumbnail_path)
    return FileResponse(
        path=str(abs_path),
        media_type="image/webp",
        content_disposition_type="inline",
        headers=FILE_SECURITY_HEADERS,
    )


@router.get("/{attachment_id}/view")
async def view_attachment_inline(
    attachment_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    attachment = await _get_viewable_attachment(db, attachment_id, current_user)
    abs_path = _resolve_path(attachment.storage_path)
    content_type = _safe_content_type(attachment)
    # Only well-known passive formats are rendered inline; everything else is a download.
    disposition = "inline" if StorageService.is_inline_safe(content_type) else "attachment"
    return FileResponse(
        path=str(abs_path),
        filename=attachment.original_filename,
        media_type=content_type,
        content_disposition_type=disposition,
        headers=_file_headers(content_type),
    )


@router.delete("/{attachment_id}")
async def delete_attachment_endpoint(
    attachment_id: int,
    current_user: User = Depends(get_current_active_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    try:
        await AttachmentService.delete_attachment(db, attachment_id, current_user)
        return Response(content="", status_code=status.HTTP_200_OK)
    except AttachmentServiceException as exc:
        raise HTTPException(status_code=400, detail=str(exc))
