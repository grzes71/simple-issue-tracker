import pytest
from sqlalchemy import select
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import create_session_token
from app.core.config import settings
from app.models.user import User
from app.models.comment import Comment
from app.services.issue_service import IssueService
from app.services.comment_service import CommentService

def set_auth_cookie(client: AsyncClient, user: User):
    token = create_session_token({"user_id": user.id})
    client.cookies.set(settings.SESSION_COOKIE_NAME, token)

@pytest.mark.asyncio
async def test_comment_lifecycle(
    client: AsyncClient,
    regular_user: User,
    second_user: User,
    admin_user: User,
    test_db: AsyncSession
):
    issue = await IssueService.create_issue(
        test_db,
        title="Issue for comments test",
        issue_type_id=1,
        reporter=regular_user
    )

    # 1. regular_user adds comment
    set_auth_cookie(client, regular_user)
    add_res = await client.post(
        f"/issues/{issue.id}/comments",
        data={"content": "Pierwszy komentarz testowy"}
    )
    assert add_res.status_code == 200
    assert "Pierwszy komentarz testowy" in add_res.text
    assert regular_user.name in add_res.text

    comment_res = await test_db.execute(select(Comment).where(Comment.issue_id == issue.id))
    comment = comment_res.scalars().first()
    assert comment is not None

    # 2. second_user cannot edit or delete comment
    set_auth_cookie(client, second_user)
    edit_forbidden = await client.post(
        f"/comments/{comment.id}/edit",
        data={"content": "Zhakowany komentarz"}
    )
    assert edit_forbidden.status_code == 400 or edit_forbidden.status_code == 403

    delete_forbidden = await client.delete(f"/comments/{comment.id}")
    assert delete_forbidden.status_code == 400 or delete_forbidden.status_code == 403

    # 3. Author (regular_user) can edit comment
    set_auth_cookie(client, regular_user)
    edit_res = await client.post(
        f"/comments/{comment.id}/edit",
        data={"content": "Zaktualizowany komentarz"}
    )
    assert edit_res.status_code == 200
    assert "Zaktualizowany komentarz" in edit_res.text

    # 4. Admin can delete comment
    set_auth_cookie(client, admin_user)
    delete_res = await client.delete(f"/comments/{comment.id}")
    assert delete_res.status_code == 200

    # Verify deleted from DB
    deleted = await CommentService.get_by_id(test_db, comment.id)
    assert deleted is None
