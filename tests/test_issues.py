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
async def test_issue_edit_permissions_and_lifecycle(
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
        reporter=regular_user,
        description="Original Description",
        assignee_id=None,
        raw_tags="tag1, tag2"
    )
    original_created_at = issue.created_at
    original_updated_at = issue.updated_at

    # 1. Non-reporter, non-admin (second_user) cannot edit -> 403
    set_auth_cookie(client, second_user)
    res_get = await client.get(f"/issues/{issue.id}/edit")
    assert res_get.status_code == 403

    res_post = await client.post(
        f"/issues/{issue.id}/edit",
        data={"title": "Hacked Title", "issue_type_id": 1}
    )
    assert res_post.status_code == 403

    # 2. Even if assigned, non-reporter non-admin cannot edit
    await IssueService.update_assignee(test_db, issue.id, second_user.id, admin_user)
    res_assignee = await client.get(f"/issues/{issue.id}/edit")
    assert res_assignee.status_code == 403

    # 3. Authenticated author (regular_user) can edit their own issue
    set_auth_cookie(client, regular_user)
    res_author_get = await client.get(f"/issues/{issue.id}/edit")
    assert res_author_get.status_code == 200

    # Attempt to change assignee_id as a regular user (should be ignored / unauthorized workflow field)
    res_author_post = await client.post(
        f"/issues/{issue.id}/edit",
        data={
            "title": "Updated Title By Reporter",
            "issue_type_id": 2, # Feature
            "description": "Updated Description",
            "tags": "updated_tag, tag2",
            "assignee_id": str(regular_user.id), # Regular user trying to reassign
            "reporter_id": str(second_user.id) # Attempt to spoof reporter
        },
        follow_redirects=False
    )
    assert res_author_post.status_code == 302
    assert res_author_post.headers["location"] == f"/issues/{issue.id}"

    # Verify DB state
    refreshed = await IssueService.get_by_id(test_db, issue.id)
    assert refreshed is not None
    assert refreshed.title == "Updated Title By Reporter"
    assert refreshed.issue_type_id == 2
    assert refreshed.description == "Updated Description"
    # Reporter was NOT changed
    assert refreshed.reporter_id == regular_user.id
    # Assignee was NOT changed by regular user (retained second_user set by admin)
    assert refreshed.assignee_id == second_user.id
    # created_at was NOT changed
    assert refreshed.created_at == original_created_at
    # updated_at was updated
    assert refreshed.updated_at >= original_updated_at

    # 4. Admin can edit any issue including assignee_id
    set_auth_cookie(client, admin_user)
    res_admin_get = await client.get(f"/issues/{issue.id}/edit")
    assert res_admin_get.status_code == 200

    res_admin_post = await client.post(
        f"/issues/{issue.id}/edit",
        data={
            "title": "Admin Modified Title",
            "issue_type_id": 1,
            "description": "Admin Description",
            "tags": "admin_tag",
            "assignee_id": str(admin_user.id),
            "reporter_id": str(admin_user.id) # Even admin cannot hijack original reporter
        },
        follow_redirects=False
    )
    assert res_admin_post.status_code == 302
    admin_refreshed = await IssueService.get_by_id(test_db, issue.id)
    assert admin_refreshed.title == "Admin Modified Title"
    assert admin_refreshed.assignee_id == admin_user.id # Admin CAN change assignee
    assert admin_refreshed.reporter_id == regular_user.id # Reporter preserved!

@pytest.mark.asyncio
async def test_issue_edit_json_api(
    client: AsyncClient,
    regular_user: User,
    second_user: User,
    test_db: AsyncSession
):
    issue = await IssueService.create_issue(
        test_db,
        title="JSON API Issue",
        issue_type_id=1,
        reporter=regular_user
    )

    # 1. Other user gets 403
    set_auth_cookie(client, second_user)
    res_forbidden = await client.post(
        f"/issues/{issue.id}/edit",
        json={"title": "Hacked JSON"},
        headers={"Content-Type": "application/json"}
    )
    assert res_forbidden.status_code == 403

    # 2. Owner succeeds
    set_auth_cookie(client, regular_user)
    res_ok = await client.post(
        f"/issues/{issue.id}/edit",
        json={
            "title": "New Title via JSON",
            "issue_type_id": 1,
            "description": "JSON Description"
        },
        headers={"Content-Type": "application/json"}
    )
    assert res_ok.status_code == 200
    data = res_ok.json()
    assert data["title"] == "New Title via JSON"
    assert data["reporter_id"] == regular_user.id

