import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.security import create_user_session_token
from app.models.issue import IssueStatus
from app.models.user import User
from app.services.issue_service import IssueService


def login(client: AsyncClient, user: User):
    client.cookies.set(settings.SESSION_COOKIE_NAME, create_user_session_token(user))


HTML = {"accept": "text/html"}


# --- Admin password reset -----------------------------------------------------

@pytest.mark.asyncio
async def test_admin_can_reset_password(
    client: AsyncClient, admin_user: User, regular_user: User, test_db: AsyncSession
):
    old_session = create_user_session_token(regular_user)
    login(client, admin_user)
    res = await client.post(
        f"/admin/users/{regular_user.id}/password", data={"new_password": "TemporaryPass2026"}, follow_redirects=False
    )
    assert res.status_code == 302
    assert "message=" in res.headers["location"]

    login_res = await client.post(
        "/auth/login", data={"email": "user@test.com", "password": "TemporaryPass2026"}, follow_redirects=False
    )
    assert login_res.status_code == 302

    # The user's sessions from before the reset no longer work
    client.cookies.clear()
    client.cookies.set(settings.SESSION_COOKIE_NAME, old_session)
    assert (await client.get("/issues", follow_redirects=False)).status_code in (302, 307)


@pytest.mark.asyncio
async def test_password_reset_requires_min_length(client: AsyncClient, admin_user: User, regular_user: User):
    login(client, admin_user)
    res = await client.post(
        f"/admin/users/{regular_user.id}/password", data={"new_password": "short"}, follow_redirects=False
    )
    assert "error=" in res.headers["location"]


@pytest.mark.asyncio
async def test_regular_user_cannot_reset_password(client: AsyncClient, regular_user: User, second_user: User):
    login(client, regular_user)
    res = await client.post(f"/admin/users/{second_user.id}/password", data={"new_password": "SomethingLong123"})
    assert res.status_code == 403


# --- Error pages ----------------------------------------------------------------

@pytest.mark.asyncio
async def test_browser_gets_html_404_page(client: AsyncClient, regular_user: User):
    login(client, regular_user)
    res = await client.get("/issues/9999", headers=HTML)
    assert res.status_code == 404
    assert res.headers["content-type"].startswith("text/html")
    assert "Nie znaleziono" in res.text
    assert 'href="/issues"' in res.text


@pytest.mark.asyncio
async def test_api_clients_still_get_json_errors(client: AsyncClient, regular_user: User):
    login(client, regular_user)
    res = await client.get("/issues/9999", headers={"accept": "application/json"})
    assert res.status_code == 404
    assert res.json()["detail"]


@pytest.mark.asyncio
async def test_login_redirect_still_works_for_browsers(client: AsyncClient):
    res = await client.get("/issues", headers=HTML, follow_redirects=False)
    assert res.status_code in (302, 307)
    assert res.headers["location"].startswith("/login")


# --- List: default view, "mine" shortcuts, sort, search ------------------------

@pytest.fixture
async def three_issues(test_db: AsyncSession, regular_user: User, second_user: User, admin_user: User):
    a = await IssueService.create_issue(test_db, title="Stare aktywne", issue_type_id=1, reporter=regular_user)
    b = await IssueService.create_issue(
        test_db, title="Przypisane do Anny", issue_type_id=1, reporter=regular_user, assignee_id=second_user.id
    )
    c = await IssueService.create_issue(test_db, title="Zamkniete 100% gotowe", issue_type_id=1, reporter=second_user)
    await IssueService.update_status(test_db, c.id, IssueStatus.CLOSED, admin_user)
    return a, b, c


@pytest.mark.asyncio
async def test_list_hides_closed_by_default(client: AsyncClient, regular_user: User, three_issues):
    login(client, regular_user)
    page = (await client.get("/issues")).text
    assert "Stare aktywne" in page
    assert "Zamkniete 100% gotowe" not in page
    assert "Zamkniete 100% gotowe" in (await client.get("/issues?status=CLOSED")).text


@pytest.mark.asyncio
async def test_mine_shortcuts(client: AsyncClient, second_user: User, three_issues):
    login(client, second_user)
    page = (await client.get("/issues")).text
    assert f'href="/issues?assignee_id={second_user.id}"' in page
    assert f'href="/issues?reporter_id={second_user.id}"' in page

    mine = (await client.get(f"/issues/table?assignee_id={second_user.id}")).text
    assert "Przypisane do Anny" in mine
    assert "Stare aktywne" not in mine


@pytest.mark.asyncio
async def test_sort_by_recently_updated(
    client: AsyncClient, test_db: AsyncSession, regular_user: User, three_issues
):
    old, newer, _ = three_issues
    await IssueService.update_status(test_db, old.id, IssueStatus.IN_PROGRESS, regular_user)
    login(client, regular_user)

    by_id = (await client.get("/issues/table")).text
    assert by_id.index("Przypisane do Anny") < by_id.index("Stare aktywne")

    by_update = (await client.get("/issues/table?sort=updated")).text
    assert by_update.index("Stare aktywne") < by_update.index("Przypisane do Anny")


@pytest.mark.asyncio
async def test_search_treats_percent_literally(client: AsyncClient, regular_user: User, three_issues):
    login(client, regular_user)
    res = (await client.get("/issues/table?status=ALL&search=%25")).text  # search for "%"
    assert "Zamkniete 100% gotowe" in res
    assert "Stare aktywne" not in res


@pytest.mark.asyncio
async def test_pagination_links_keep_encoded_filters(
    client: AsyncClient, test_db: AsyncSession, regular_user: User
):
    for i in range(21):
        await IssueService.create_issue(test_db, title=f"R&D {i}", issue_type_id=1, reporter=regular_user)
    login(client, regular_user)
    res = (await client.get("/issues/table?search=R%26D&sort=updated")).text
    assert "search=R%26D" in res
    assert "sort=updated" in res
