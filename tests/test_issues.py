import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import create_session_token
from app.core.config import settings
from app.models.user import User
from app.models.issue import Issue, IssueStatus
from app.services.issue_service import IssueService

def set_auth_cookie(client: AsyncClient, user: User):
    token = create_session_token({"user_id": user.id})
    client.cookies.set(settings.SESSION_COOKIE_NAME, token)

@pytest.mark.asyncio
async def test_create_issue_success(client: AsyncClient, regular_user: User, test_db: AsyncSession):
    set_auth_cookie(client, regular_user)
    
    response = await client.post(
        "/issues/new",
        data={
            "title": "Błąd formularza logowania",
            "issue_type_id": 1, # Bug
            "description": "Formularz zwraca błąd 500 po kliknięciu.",
            "tags": "frontend, auth, bug"
        },
        follow_redirects=False
    )
    assert response.status_code == 302
    assert response.headers["location"].startswith("/issues/")
    
    # Check DB
    issue_id = int(response.headers["location"].split("/")[-1])
    issue = await IssueService.get_by_id(test_db, issue_id)
    assert issue is not None
    assert issue.title == "Błąd formularza logowania"
    assert issue.status == IssueStatus.OPEN
    assert issue.reporter_id == regular_user.id
    assert len(issue.tags) == 3

@pytest.mark.asyncio
async def test_create_issue_validation_empty_title(client: AsyncClient, regular_user: User):
    set_auth_cookie(client, regular_user)
    
    response = await client.post(
        "/issues/new",
        data={
            "title": "   ",
            "issue_type_id": 1,
            "description": "Opis"
        },
        follow_redirects=False
    )
    assert response.status_code == 400
    assert "Tytuł zgłoszenia jest wymagany" in response.text

@pytest.mark.asyncio
async def test_create_issue_inactive_type_rejected(client: AsyncClient, regular_user: User):
    set_auth_cookie(client, regular_user)
    
    response = await client.post(
        "/issues/new",
        data={
            "title": "Zgłoszenie z nieaktywnym typem",
            "issue_type_id": 4, # InactiveType from fixture
            "description": "Opis"
        },
        follow_redirects=False
    )
    assert response.status_code == 400
    assert "nie istnieje lub jest nieaktywny" in response.text

@pytest.mark.asyncio
async def test_status_transitions_and_closed_at(
    client: AsyncClient,
    regular_user: User,
    test_db: AsyncSession
):
    set_auth_cookie(client, regular_user)
    
    issue = await IssueService.create_issue(
        test_db,
        title="Test Status Flow",
        issue_type_id=1,
        reporter=regular_user
    )
    assert issue.status == IssueStatus.OPEN
    assert issue.closed_at is None

    # Transition OPEN -> IN_PROGRESS
    response = await client.post(
        f"/issues/{issue.id}/status",
        data={"status": "IN_PROGRESS"},
        follow_redirects=False
    )
    assert response.status_code == 302
    updated = await IssueService.get_by_id(test_db, issue.id)
    assert updated.status == IssueStatus.IN_PROGRESS
    assert updated.closed_at is None

    # Transition IN_PROGRESS -> CLOSED
    response = await client.post(
        f"/issues/{issue.id}/status",
        data={"status": "CLOSED"},
        follow_redirects=False
    )
    assert response.status_code == 302
    updated = await IssueService.get_by_id(test_db, issue.id)
    assert updated.status == IssueStatus.CLOSED
    assert updated.closed_at is not None

    # Transition CLOSED -> OPEN (Reopen)
    response = await client.post(
        f"/issues/{issue.id}/status",
        data={"status": "OPEN"},
        follow_redirects=False
    )
    assert response.status_code == 302
    updated = await IssueService.get_by_id(test_db, issue.id)
    assert updated.status == IssueStatus.OPEN
    assert updated.closed_at is None

@pytest.mark.asyncio
async def test_issue_edit_permissions(
    client: AsyncClient,
    regular_user: User,
    second_user: User,
    admin_user: User,
    test_db: AsyncSession
):
    # Created by regular_user
    issue = await IssueService.create_issue(
        test_db,
        title="Original Title",
        issue_type_id=1,
        reporter=regular_user
    )

    # 1. Non-reporter, non-assignee, non-admin (second_user) tries to edit
    set_auth_cookie(client, second_user)
    res = await client.get(f"/issues/{issue.id}/edit")
    assert res.status_code == 403

    res_post = await client.post(
        f"/issues/{issue.id}/edit",
        data={"title": "Hacked Title", "issue_type_id": 1}
    )
    assert res_post.status_code == 400 or res_post.status_code == 403

    # 2. Assignee is set to second_user
    await IssueService.update_assignee(test_db, issue.id, second_user.id, admin_user)
    # Now second_user is assignee, can edit
    res_assignee = await client.get(f"/issues/{issue.id}/edit")
    assert res_assignee.status_code == 200

    # 3. Admin can edit anything
    set_auth_cookie(client, admin_user)
    res_admin = await client.get(f"/issues/{issue.id}/edit")
    assert res_admin.status_code == 200
