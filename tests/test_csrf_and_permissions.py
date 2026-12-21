from pathlib import Path
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.security import create_user_session_token, generate_csrf_token
from app.models.issue import IssueStatus
from app.models.user import User
from app.services.issue_service import IssueService


def login(client: AsyncClient, user: User) -> str:
    token = create_user_session_token(user)
    client.cookies.set(settings.SESSION_COOKIE_NAME, token)
    return token


# --- CSRF is enforced (tests used to bypass it) -------------------------------

@pytest.mark.asyncio
async def test_post_without_csrf_token_is_rejected(raw_client: AsyncClient, regular_user: User):
    login(raw_client, regular_user)
    res = await raw_client.post("/issues/new", data={"title": "No token", "issue_type_id": "1"})
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_post_with_token_from_other_session_is_rejected(
    raw_client: AsyncClient, regular_user: User, second_user: User
):
    login(raw_client, regular_user)
    foreign_token = generate_csrf_token(create_user_session_token(second_user))
    res = await raw_client.post(
        "/issues/new", data={"title": "Foreign token", "issue_type_id": "1", "csrf_token": foreign_token}
    )
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_post_with_form_csrf_token_is_accepted(raw_client: AsyncClient, regular_user: User):
    session = login(raw_client, regular_user)
    res = await raw_client.post(
        "/issues/new",
        data={"title": "With token", "issue_type_id": "1", "csrf_token": generate_csrf_token(session)},
        follow_redirects=False,
    )
    assert res.status_code == 302


# --- D1: assignee may change status, only admins assign -----------------------

@pytest.mark.asyncio
async def test_assignee_can_change_status_but_not_edit(
    client: AsyncClient, test_db: AsyncSession, regular_user: User, second_user: User
):
    issue = await IssueService.create_issue(
        test_db, title="Assigned", issue_type_id=1, reporter=regular_user, assignee_id=second_user.id
    )
    login(client, second_user)

    res = await client.post(f"/issues/{issue.id}/status", data={"status": "IN_PROGRESS"}, follow_redirects=False)
    assert res.status_code == 302
    refreshed = await IssueService.get_by_id(test_db, issue.id)
    assert refreshed.status == IssueStatus.IN_PROGRESS

    assert (await client.get(f"/issues/{issue.id}/edit")).status_code == 403


@pytest.mark.asyncio
async def test_unrelated_user_cannot_change_status(
    client: AsyncClient, test_db: AsyncSession, regular_user: User, second_user: User
):
    issue = await IssueService.create_issue(test_db, title="Not yours", issue_type_id=1, reporter=regular_user)
    login(client, second_user)
    res = await client.post(f"/issues/{issue.id}/status", data={"status": "CLOSED"})
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_assignee_form_shown_only_to_admin(
    client: AsyncClient, test_db: AsyncSession, regular_user: User, admin_user: User
):
    issue = await IssueService.create_issue(test_db, title="Form visibility", issue_type_id=1, reporter=regular_user)

    login(client, regular_user)
    page = (await client.get(f"/issues/{issue.id}")).text
    assert f'action="/issues/{issue.id}/assignee"' not in page
    assert f'action="/issues/{issue.id}/status"' in page

    login(client, admin_user)
    page = (await client.get(f"/issues/{issue.id}")).text
    assert f'action="/issues/{issue.id}/assignee"' in page


# --- W7: bad input gives 400, not 500 -------------------------------------------

@pytest.mark.asyncio
async def test_comment_on_missing_issue(client: AsyncClient, regular_user: User):
    login(client, regular_user)
    res = await client.post("/issues/9999/comments", data={"content": "Hello"})
    assert res.status_code == 400


@pytest.mark.asyncio
async def test_title_too_long(client: AsyncClient, regular_user: User):
    login(client, regular_user)
    res = await client.post("/issues/new", data={"title": "x" * 256, "issue_type_id": "1"})
    assert res.status_code == 400
    assert "255" in res.text


@pytest.mark.asyncio
async def test_non_numeric_assignee(client: AsyncClient, regular_user: User):
    login(client, regular_user)
    res = await client.post("/issues/new", data={"title": "Bad id", "issue_type_id": "1", "assignee_id": "abc"})
    assert res.status_code == 400


# --- W8: test uploads stay out of the repository ------------------------------

def test_uploads_go_to_temporary_directory():
    repo_data = (Path(__file__).resolve().parent.parent / "data").resolve()
    assert not Path(settings.UPLOAD_DIR).resolve().is_relative_to(repo_data)
