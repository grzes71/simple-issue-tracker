from typing import Optional
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.comment import Comment
from app.models.issue import Issue
from app.models.user import User, UserRole

class CommentServiceException(Exception):
    pass

class CommentService:
    @staticmethod
    def can_modify(user: User, comment: Comment) -> bool:
        if not user or not user.is_active:
            return False
        if user.role == UserRole.ADMIN:
            return True
        return comment.author_id == user.id

    @staticmethod
    async def get_by_id(session: AsyncSession, comment_id: int) -> Optional[Comment]:
        from sqlalchemy.orm import selectinload, joinedload
        result = await session.execute(
            select(Comment)
            .where(Comment.id == comment_id)
            .options(
                joinedload(Comment.author),
                selectinload(Comment.attachments)
            )
            .execution_options(populate_existing=True)
        )
        return result.scalars().first()

    @staticmethod
    async def add_comment(
        session: AsyncSession,
        issue_id: int,
        author: User,
        content: str
    ) -> Comment:
        if not author or not author.is_active:
            raise CommentServiceException("Użytkownik nie ma uprawnień do komentowania.")
        
        clean_content = content.strip()
        if not clean_content:
            raise CommentServiceException("Treść komentarza nie może być pusta.")

        issue_exists = await session.scalar(select(Issue.id).where(Issue.id == issue_id))
        if not issue_exists:
            raise CommentServiceException("Zgłoszenie nie istnieje.")

        now = datetime.now(timezone.utc)
        comment = Comment(
            issue_id=issue_id,
            author_id=author.id,
            content=clean_content,
            created_at=now,
            updated_at=now,  # identical timestamps mean "never edited"
        )
        session.add(comment)
        await session.commit()
        await session.refresh(comment)
        return comment

    @staticmethod
    async def update_comment(
        session: AsyncSession,
        comment_id: int,
        content: str,
        current_user: User
    ) -> Comment:
        comment = await CommentService.get_by_id(session, comment_id)
        if not comment:
            raise CommentServiceException("Komentarz nie istnieje.")

        if not CommentService.can_modify(current_user, comment):
            raise CommentServiceException("Brak uprawnień do edycji tego komentarza.")

        clean_content = content.strip()
        if not clean_content:
            raise CommentServiceException("Treść komentarza nie może być pusta.")

        comment.content = clean_content
        comment.updated_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(comment)
        return comment

    @staticmethod
    async def delete_comment(
        session: AsyncSession,
        comment_id: int,
        current_user: User
    ) -> bool:
        comment = await CommentService.get_by_id(session, comment_id)
        if not comment:
            raise CommentServiceException("Komentarz nie istnieje.")

        if not CommentService.can_modify(current_user, comment):
            raise CommentServiceException("Brak uprawnień do usunięcia tego komentarza.")

        await session.delete(comment)
        await session.commit()
        return True
