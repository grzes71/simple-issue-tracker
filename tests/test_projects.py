import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.security import create_user_session_token
from app.models.user import User
from app.services.issue_service import IssueService, IssueServiceException
from app.services.project_service import ProjectService, ProjectServiceException


def login(client: AsyncClient, user: User):
    client.cookies.set(settings.SESSION_COOKIE_NAME, create_user_session_token(user))


@pytest.fixture
async def shop(test_db: AsyncSession):
    return await ProjectService.create_project(
        test_db, name="Sklep", description="Sklep internetowy", raw_tags="frontend, płatności"
    )


# --- Admin panel ---------------------------------------------------------------

@pytest.mark.asyncio
async def test_admin_creates_project_with_allowed_tags(client: AsyncClient, admin_user: User, test_db: AsyncSession):
    login(client, admin_user)
    res = await client.post(
        "/admin/projects",
        data={"name": "Aplikacja mobilna", "description": "iOS i Android", "tags": "ios, android, ios"},
        follow_redirects=False,
    )
    assert res.status_code == 302
    projects = await ProjectService.list_all(test_db)
    assert [p.name for p in projects] == ["Aplikacja mobilna"]
    assert [t.name for t in projects[0].allowed_tags] == ["android", "ios"]

    page = (await client.get("/admin/projects")).text
    assert "Aplikacja mobilna" in page and "#android" in page


@pytest.mark.asyncio
async def test_duplicate_project_name_rejected(client: AsyncClient, admin_user: User, shop):
    login(client, admin_user)
    res = await client.post("/admin/projects", data={"name": "Sklep"})
    assert res.status_code == 400
    assert "już istnieje" in res.text


@pytest.mark.asyncio
async def test_only_admin_manages_projects(client: AsyncClient, regular_user: User):
    login(client, regular_user)
    assert (await client.get("/admin/projects")).status_code == 403
    assert (await client.post("/admin/projects", data={"name": "X"})).status_code == 403


@pytest.mark.asyncio
async def test_admin_edits_project(client: AsyncClient, admin_user: User, shop, test_db: AsyncSession):
    login(client, admin_user)
    res = await client.post(
        f"/admin/projects/{shop.id}",
        data={"name": "Sklep 2.0", "description": "", "tags": "frontend, backend"},
        follow_redirects=False,
    )
    assert "message=" in res.headers["location"]
    project = await ProjectService.get_by_id(test_db, shop.id)
    assert project.name == "Sklep 2.0"
    assert project.description is None
    assert {t.name for t in project.allowed_tags} == {"frontend", "backend"}


@pytest.mark.asyncio
async def test_cannot_remove_tag_used_by_project_issue(test_db: AsyncSession, regular_user: User, shop):
    await IssueService.create_issue(
        test_db, title="Koszyk", issue_type_id=1, reporter=regular_user, project_id=shop.id, raw_tags="płatności"
    )
    with pytest.raises(ProjectServiceException, match="płatności"):
        await ProjectService.update_project(test_db, shop.id, name="Sklep", raw_tags="frontend")

    # Removing an unused tag is fine
    project = await ProjectService.update_project(test_db, shop.id, name="Sklep", raw_tags="płatności")
    assert [t.name for t in project.allowed_tags] == ["płatności"]


# --- Allowed tags on issues ----------------------------------------------------

@pytest.mark.asyncio
async def test_issue_in_project_accepts_only_allowed_tags(client: AsyncClient, regular_user: User, shop):
    login(client, regular_user)
    ok = await client.post(
        "/issues/new",
        data={"title": "Przycisk", "issue_type_id": "1", "project_id": str(shop.id), "tags": "frontend"},
        follow_redirects=False,
    )
    assert ok.status_code == 302

    bad = await client.post(
        "/issues/new",
        data={"title": "Zły tag", "issue_type_id": "1", "project_id": str(shop.id), "tags": "frontend, backend"},
    )
    assert bad.status_code == 400
    assert "backend" in bad.text
    assert "Dozwolone: frontend, płatności" in bad.text


@pytest.mark.asyncio
async def test_disallowed_tag_is_not_created(test_db: AsyncSession, regular_user: User, shop):
    from app.services.tag_service import TagService
    with pytest.raises(IssueServiceException):
        await IssueService.create_issue(
            test_db, title="X", issue_type_id=1, reporter=regular_user, project_id=shop.id, raw_tags="nowy-tag"
        )
    assert "nowy-tag" not in {t.name for t in await TagService.list_all(test_db)}


@pytest.mark.asyncio
async def test_issue_without_project_accepts_any_tags(test_db: AsyncSession, regular_user: User, shop):
    issue = await IssueService.create_issue(
        test_db, title="Wolne", issue_type_id=1, reporter=regular_user, raw_tags="cokolwiek"
    )
    assert issue.project_id is None
    assert [t.name for t in issue.tags] == ["cokolwiek"]


@pytest.mark.asyncio
async def test_edit_validates_tags_against_locked_project(client: AsyncClient, regular_user: User, shop, test_db):
    issue = await IssueService.create_issue(
        test_db, title="Edycja", issue_type_id=1, reporter=regular_user, project_id=shop.id, raw_tags="frontend"
    )
    login(client, regular_user)
    # The locked project field is not submitted by the form
    res = await client.post(f"/issues/{issue.id}/edit", data={"title": "Edycja", "issue_type_id": "1", "tags": "inne"})
    assert res.status_code == 400
    assert "inne" in res.text


@pytest.mark.asyncio
async def test_unknown_project_rejected(client: AsyncClient, regular_user: User):
    login(client, regular_user)
    res = await client.post("/issues/new", data={"title": "X", "issue_type_id": "1", "project_id": "999"})
    assert res.status_code == 400


# --- Project is fixed once set ------------------------------------------------

@pytest.mark.asyncio
async def test_project_cannot_be_changed(client: AsyncClient, regular_user: User, shop, test_db: AsyncSession):
    other = await ProjectService.create_project(test_db, name="Blog", raw_tags="frontend")
    issue = await IssueService.create_issue(
        test_db, title="Stały projekt", issue_type_id=1, reporter=regular_user, project_id=shop.id
    )
    login(client, regular_user)
    res = await client.post(
        f"/issues/{issue.id}/edit", data={"title": "Stały projekt", "issue_type_id": "1", "project_id": str(other.id)}
    )
    assert res.status_code == 400
    assert "nie można zmienić" in res.text
    assert (await IssueService.get_by_id(test_db, issue.id)).project_id == shop.id

    # Editing without the field keeps the project
    res = await client.post(
        f"/issues/{issue.id}/edit", data={"title": "Nowy tytuł", "issue_type_id": "1"}, follow_redirects=False
    )
    assert res.status_code == 302
    assert (await IssueService.get_by_id(test_db, issue.id)).project_id == shop.id


@pytest.mark.asyncio
async def test_project_can_be_set_once_later(client: AsyncClient, regular_user: User, shop, test_db: AsyncSession):
    issue = await IssueService.create_issue(test_db, title="Bez projektu", issue_type_id=1, reporter=regular_user)
    login(client, regular_user)
    res = await client.post(
        f"/issues/{issue.id}/edit",
        data={"title": "Bez projektu", "issue_type_id": "1", "project_id": str(shop.id)},
        follow_redirects=False,
    )
    assert res.status_code == 302
    assert (await IssueService.get_by_id(test_db, issue.id)).project_id == shop.id

    form = (await client.get(f"/issues/{issue.id}/edit")).text
    assert 'name="project_id"' not in form
    assert "Projektu nie można zmienić" in form


# --- List and detail ------------------------------------------------------------

@pytest.mark.asyncio
async def test_filter_by_project(client: AsyncClient, regular_user: User, shop, test_db: AsyncSession):
    await IssueService.create_issue(test_db, title="W sklepie", issue_type_id=1, reporter=regular_user, project_id=shop.id)
    await IssueService.create_issue(test_db, title="Poza projektem", issue_type_id=1, reporter=regular_user)
    login(client, regular_user)

    in_shop = (await client.get(f"/issues/table?project_id={shop.id}")).text
    assert "W sklepie" in in_shop and "Poza projektem" not in in_shop

    without = (await client.get("/issues/table?project_id=-1")).text
    assert "Poza projektem" in without and "W sklepie" not in without

    page = (await client.get("/issues")).text
    assert "📁 Sklep" in page


@pytest.mark.asyncio
async def test_detail_shows_project(client: AsyncClient, regular_user: User, shop, test_db: AsyncSession):
    issue = await IssueService.create_issue(test_db, title="Detal", issue_type_id=1, reporter=regular_user, project_id=shop.id)
    login(client, regular_user)
    page = (await client.get(f"/issues/{issue.id}")).text
    assert f'href="/issues?project_id={shop.id}"' in page
