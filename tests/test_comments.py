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
async def test_comment_lifecycle_and_authorization(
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
    original_created_at = comment.created_at
    original_updated_at = comment.updated_at

    # 2. second_user cannot view edit form or edit comment -> 403
    set_auth_cookie(client, second_user)
    edit_form_forbidden = await client.get(f"/comments/{comment.id}/edit")
    assert edit_form_forbidden.status_code == 403

    edit_forbidden = await client.post(
        f"/comments/{comment.id}/edit",
        data={"content": "Zhakowany komentarz"}
    )
    assert edit_forbidden.status_code == 403

    delete_forbidden = await client.delete(f"/comments/{comment.id}")
    assert delete_forbidden.status_code == 403

    # 3. Empty content is rejected (400)
    set_auth_cookie(client, regular_user)
    empty_edit = await client.post(
        f"/comments/{comment.id}/edit",
        data={"content": "   "}
    )
    assert empty_edit.status_code == 400
    assert "nie może być pusta" in empty_edit.text

    # 4. Author (regular_user) can view edit form and cancel
    edit_form = await client.get(f"/comments/{comment.id}/edit")
    assert edit_form.status_code == 200
    assert "Edycja komentarza" in edit_form.text

    cancel_view = await client.get(f"/comments/{comment.id}/view")
    assert cancel_view.status_code == 200
    assert "Pierwszy komentarz testowy" in cancel_view.text

    # 5. Author (regular_user) can edit their own comment
    edit_res = await client.post(
        f"/comments/{comment.id}/edit",
        data={
            "content": "Zaktualizowany komentarz przez autora",
            "author_id": str(second_user.id), # Malicious injection attempt
            "issue_id": "999" # Malicious injection attempt
        }
    )
    assert edit_res.status_code == 200
    assert "Zaktualizowany komentarz przez autora" in edit_res.text
    assert "(edytowano" in edit_res.text

    # Verify DB preservation: author, issue_id, created_at preserved; updated_at updated
    refreshed_comment = await CommentService.get_by_id(test_db, comment.id)
    assert refreshed_comment is not None
    assert refreshed_comment.content == "Zaktualizowany komentarz przez autora"
    assert refreshed_comment.author_id == regular_user.id
    assert refreshed_comment.issue_id == issue.id
    assert refreshed_comment.created_at == original_created_at
    assert refreshed_comment.updated_at >= original_updated_at

    # 6. Admin can edit any comment
    set_auth_cookie(client, admin_user)
    admin_edit = await client.post(
        f"/comments/{comment.id}/edit",
        data={"content": "Komentarz zmodyfikowany przez administratora"}
    )
    assert admin_edit.status_code == 200
    admin_refreshed = await CommentService.get_by_id(test_db, comment.id)
    assert admin_refreshed.content == "Komentarz zmodyfikowany przez administratora"
    assert admin_refreshed.author_id == regular_user.id # Author preserved

    # 7. Admin can delete comment
    delete_res = await client.delete(f"/comments/{comment.id}")
    assert delete_res.status_code == 200

    # Verify deleted from DB
    deleted = await CommentService.get_by_id(test_db, comment.id)
    assert deleted is None

@pytest.mark.asyncio
async def test_comment_edit_json_api(
    client: AsyncClient,
    regular_user: User,
    second_user: User,
    test_db: AsyncSession
):
    issue = await IssueService.create_issue(
        test_db,
        title="JSON Comment Issue",
        issue_type_id=1,
        reporter=regular_user
    )
    comment = await CommentService.add_comment(
        test_db,
        issue_id=issue.id,
        author=regular_user,
        content="Original JSON Comment"
    )

    # 1. Non-author gets 403
    set_auth_cookie(client, second_user)
    res_forbidden = await client.post(
        f"/comments/{comment.id}/edit",
        json={"content": "Hacked JSON content"},
        headers={"Content-Type": "application/json"}
    )
    assert res_forbidden.status_code == 403

    # 2. Author succeeds
    set_auth_cookie(client, regular_user)
    res_ok = await client.post(
        f"/comments/{comment.id}/edit",
        json={"content": "Updated JSON Comment Content"},
        headers={"Content-Type": "application/json"}
    )
    assert res_ok.status_code == 200
    data = res_ok.json()
    assert data["content"] == "Updated JSON Comment Content"
    assert data["author_id"] == regular_user.id
    assert data["issue_id"] == issue.id
