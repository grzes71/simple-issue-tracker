from typing import Optional, List, Sequence
from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import joinedload
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.models.attachment import Attachment
from app.models.user import User, UserRole
from app.services.storage_service import StorageService, StorageException

class AttachmentServiceException(Exception):
    pass

class AttachmentService:
    @staticmethod
    def can_view(user: User, attachment: Attachment) -> bool:
        if not user or not user.is_active:
            return False
        return True

    @staticmethod
    def can_delete(user: User, attachment: Attachment) -> bool:
        if not user or not user.is_active:
            return False
        if user.role == UserRole.ADMIN:
            return True
        return attachment.uploaded_by_id == user.id

    @staticmethod
    async def get_by_id(session: AsyncSession, attachment_id: int) -> Optional[Attachment]:
        result = await session.execute(
            select(Attachment)
            .where(Attachment.id == attachment_id)
            .options(
                joinedload(Attachment.uploaded_by),
                joinedload(Attachment.issue),
                joinedload(Attachment.comment)
            )
        )
        return result.scalars().first()

    @staticmethod
    def _reject_if_too_large(file) -> None:
        """Check the size Starlette already knows (the upload is spooled to disk)
        before reading the whole file into memory."""
        size = getattr(file, "size", None)
        if isinstance(size, int) and size > settings.MAX_UPLOAD_SIZE:
            max_mb = settings.MAX_UPLOAD_SIZE / (1024 * 1024)
            raise AttachmentServiceException(
                f"Plik '{file.filename}' ({size / (1024 * 1024):.1f} MB) przekracza limit {max_mb:.1f} MB."
            )

    @staticmethod
    async def _read_file_content(file) -> bytes:
        if hasattr(file, "read"):
            read_fn = file.read
            if callable(read_fn):
                res = read_fn()
                if hasattr(res, "__await__"):
                    return await res
                return res
        return b""

    @classmethod
    async def upload_for_issue(
        cls,
        session: AsyncSession,
        issue_id: int,
        files: List[UploadFile],
        user: User
    ) -> List[Attachment]:
        if not user or not user.is_active:
            raise AttachmentServiceException("Nieaktywny użytkownik nie może dodawać załączników.")

        created_attachments: List[Attachment] = []
        for file in files:
            if not file or not getattr(file, "filename", None):
                continue

            cls._reject_if_too_large(file)
            content = await cls._read_file_content(file)
            if len(content) == 0:
                continue

            try:
                (
                    orig_name,
                    storage_path,
                    file_size,
                    is_image,
                    thumb_path,
                    detected_type
                ) = await StorageService.save_file(
                    filename=file.filename,
                    content=content,
                    content_type=getattr(file, "content_type", None)
                )

                attachment = Attachment(
                    original_filename=orig_name,
                    stored_filename=storage_path.split("/")[-1],
                    content_type=detected_type,
                    file_size=file_size,
                    storage_path=storage_path,
                    thumbnail_path=thumb_path,
                    is_image=is_image,
                    uploaded_by_id=user.id,
                    issue_id=issue_id,
                    comment_id=None
                )
                session.add(attachment)
                created_attachments.append(attachment)
            except StorageException as exc:
                raise AttachmentServiceException(str(exc))

        if created_attachments:
            await session.commit()
            for att in created_attachments:
                await session.refresh(att)

        return created_attachments

    @classmethod
    async def upload_for_comment(
        cls,
        session: AsyncSession,
        comment_id: int,
        files: List[UploadFile],
        user: User
    ) -> List[Attachment]:
        if not user or not user.is_active:
            raise AttachmentServiceException("Nieaktywny użytkownik nie może dodawać załączników.")

        created_attachments: List[Attachment] = []
        for file in files:
            if not file or not getattr(file, "filename", None):
                continue

            cls._reject_if_too_large(file)
            content = await cls._read_file_content(file)
            if len(content) == 0:
                continue

            try:
                (
                    orig_name,
                    storage_path,
                    file_size,
                    is_image,
                    thumb_path,
                    detected_type
                ) = await StorageService.save_file(
                    filename=file.filename,
                    content=content,
                    content_type=getattr(file, "content_type", None)
                )

                attachment = Attachment(
                    original_filename=orig_name,
                    stored_filename=storage_path.split("/")[-1],
                    content_type=detected_type,
                    file_size=file_size,
                    storage_path=storage_path,
                    thumbnail_path=thumb_path,
                    is_image=is_image,
                    uploaded_by_id=user.id,
                    issue_id=None,
                    comment_id=comment_id
                )
                session.add(attachment)
                created_attachments.append(attachment)
            except StorageException as exc:
                raise AttachmentServiceException(str(exc))

        if created_attachments:
            await session.commit()
            for att in created_attachments:
                await session.refresh(att)

        return created_attachments

    @classmethod
    async def delete_attachment(
        cls,
        session: AsyncSession,
        attachment_id: int,
        user: User
    ) -> bool:
        attachment = await cls.get_by_id(session, attachment_id)
        if not attachment:
            raise AttachmentServiceException("Załącznik nie istnieje.")

        if not cls.can_delete(user, attachment):
            raise AttachmentServiceException("Brak uprawnień do usunięcia tego załącznika.")

        storage_path = attachment.storage_path
        thumb_path = attachment.thumbnail_path

        await session.delete(attachment)
        await session.commit()

        # Delete physical files from disk
        StorageService.delete_file(storage_path)
        StorageService.delete_file(thumb_path)

        return True
