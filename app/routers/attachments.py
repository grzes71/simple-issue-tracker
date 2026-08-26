import os
from fastapi import APIRouter, Depends, HTTPException, status, Response
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.models.user import User
from app.services.attachment_service import AttachmentService, AttachmentServiceException
from app.services.storage_service import StorageService
from app.routers.deps import get_current_active_user, verify_csrf_dependency

router = APIRouter(prefix="/attachments", tags=["attachments"])

@router.get("/{attachment_id}/download")
async def download_attachment(
    attachment_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    attachment = await AttachmentService.get_by_id(db, attachment_id)
    if not attachment:
        raise HTTPException(status_code=404, detail="Załącznik nie został odnaleziony.")

    if not AttachmentService.can_view(current_user, attachment):
        raise HTTPException(status_code=403, detail="Brak uprawnień do pobrania tego pliku.")

    try:
        abs_path = StorageService.get_absolute_path(attachment.storage_path)
        if not abs_path.exists():
            raise HTTPException(status_code=404, detail="Fizyczny plik nie został odnaleziony na dysku.")

        return FileResponse(
            path=str(abs_path),
            filename=attachment.original_filename,
            media_type=attachment.content_type,
            content_disposition_type="attachment"
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.get("/{attachment_id}/thumbnail")
async def get_attachment_thumbnail(
    attachment_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    attachment = await AttachmentService.get_by_id(db, attachment_id)
    if not attachment:
        raise HTTPException(status_code=404, detail="Załącznik nie został odnaleziony.")

    if not AttachmentService.can_view(current_user, attachment):
        raise HTTPException(status_code=403, detail="Brak uprawnień do wyświetlenia miniatury.")

    if not attachment.is_image or not attachment.thumbnail_path:
        raise HTTPException(status_code=400, detail="Załącznik nie posiada miniatury.")

    try:
        abs_path = StorageService.get_absolute_path(attachment.thumbnail_path)
        if not abs_path.exists():
            # Fallback to original if thumbnail missing
            abs_path = StorageService.get_absolute_path(attachment.storage_path)

        return FileResponse(
            path=str(abs_path),
            media_type="image/webp",
            content_disposition_type="inline"
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.get("/{attachment_id}/view")
async def view_attachment_inline(
    attachment_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    attachment = await AttachmentService.get_by_id(db, attachment_id)
    if not attachment:
        raise HTTPException(status_code=404, detail="Załącznik nie został odnaleziony.")

    if not AttachmentService.can_view(current_user, attachment):
        raise HTTPException(status_code=403, detail="Brak uprawnień do podglądu pliku.")

    try:
        abs_path = StorageService.get_absolute_path(attachment.storage_path)
        if not abs_path.exists():
            raise HTTPException(status_code=404, detail="Fizyczny plik nie został odnaleziony na dysku.")

        return FileResponse(
            path=str(abs_path),
            filename=attachment.original_filename,
            media_type=attachment.content_type,
            content_disposition_type="inline"
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))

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
