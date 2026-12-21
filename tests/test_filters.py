import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User
from app.services.issue_service import IssueService
from app.models.issue import IssueStatus
from app.core.security import create_user_session_token
from app.core.config import settings

def set_auth_cookie(client: AsyncClient, user: User):
    token = create_user_session_token(user)
    client.cookies.set(settings.SESSION_COOKIE_NAME, token)

@pytest.mark.asyncio
async def test_multi_criteria_filtering_service(
    test_db: AsyncSession,
    regular_user: User,
    admin_user: User
):
    # Create test issues
    # Issue 1: Bug, OPEN, assignee=None, tags=[frontend, auth]
    i1 = await IssueService.create_issue(
        test_db,
        title="Formularz logowania błąd 500",
        description="Szczegóły błędu logowania",
        issue_type_id=1, # Bug
        reporter=regular_user,
        assignee_id=None,
        raw_tags="frontend, auth"
    )

    # Issue 2: Feature, OPEN, assignee=regular_user, tags=[backend, export]
    i2 = await IssueService.create_issue(
        test_db,
        title="Eksport raportów do CSV",
        description="Generowanie pliku CSV",
        issue_type_id=2, # Feature
        reporter=admin_user,
        assignee_id=regular_user.id,
        raw_tags="backend, export"
    )

    # Issue 3: Bug, CLOSED, assignee=regular_user, tags=[frontend, css]
    i3 = await IssueService.create_issue(
        test_db,
        title="Błędne kolory w menu",
        description="Poprawka styli CSS",
        issue_type_id=1, # Bug
        reporter=regular_user,
        assignee_id=regular_user.id,
        raw_tags="frontend, css"
    )
    await IssueService.update_status(test_db, i3.id, IssueStatus.CLOSED, admin_user)

    # Test 1: Search by text "logowania"
    items, count, pages = await IssueService.list_issues(test_db, search="logowania")
    assert count == 1
    assert items[0].id == i1.id

    # Test 2: Filter by status OPEN
    items, count, pages = await IssueService.list_issues(test_db, status="OPEN")
    assert count == 2

    # Test 3: Filter by status OPEN AND issue_type_id 1 (Bug) -> should be only i1
    items, count, pages = await IssueService.list_issues(test_db, status="OPEN", type_id=1)
    assert count == 1
    assert items[0].id == i1.id

    # Test 4: Filter by Tag 'frontend' -> i1 and i3
    frontend_tag_id = i1.tags[0].id if i1.tags[0].name == "frontend" else i1.tags[1].id
    items, count, pages = await IssueService.list_issues(test_db, tag_id=frontend_tag_id)
    assert count == 2

    # Test 5: Filter by Tag 'frontend' AND status 'CLOSED' -> should only be i3
    items, count, pages = await IssueService.list_issues(test_db, tag_id=frontend_tag_id, status="CLOSED")
    assert count == 1
    assert items[0].id == i3.id

    # Test 6: Filter by Assignee (regular_user) -> i2 and i3
    items, count, pages = await IssueService.list_issues(test_db, assignee_id=regular_user.id)
    assert count == 2

    # Test 7: Filter by unassigned (assignee_id = -1) -> i1
    items, count, pages = await IssueService.list_issues(test_db, assignee_id=-1)
    assert count == 1
    assert items[0].id == i1.id

    # Test 8: Empty/whitespace search is ignored
    items_empty, count_empty, _ = await IssueService.list_issues(test_db, search="   ")
    assert count_empty == 3

    # Test 9: Pagination
    items_p1, count_p, total_pages = await IssueService.list_issues(test_db, page=1, page_size=2)
    assert count_p == 3
    assert total_pages == 2
    assert len(items_p1) == 2


@pytest.mark.asyncio
async def test_issues_table_endpoint_filtering_and_pagination(
    client: AsyncClient,
    test_db: AsyncSession,
    regular_user: User,
    admin_user: User
):
    set_auth_cookie(client, regular_user)

    # Create issues
    i1 = await IssueService.create_issue(
        test_db,
        title="Błąd autoryzacji sesji",
        description="Opis błędu",
        issue_type_id=1,
        reporter=regular_user,
        assignee_id=None,
        raw_tags="security, auth"
    )
    i2 = await IssueService.create_issue(
        test_db,
        title="Nowy widok raportów",
        description="Opis funkcji",
        issue_type_id=2,
        reporter=admin_user,
        assignee_id=regular_user.id,
        raw_tags="reports"
    )
    i3 = await IssueService.create_issue(
        test_db,
        title="Poprawa nawigacji",
        description="Menu górne",
        issue_type_id=1,
        reporter=regular_user,
        assignee_id=regular_user.id,
        raw_tags="frontend"
    )
    await IssueService.update_status(test_db, i3.id, IssueStatus.CLOSED, admin_user)

    # 1. /issues/table with no filters: closed issues are hidden by default
    res = await client.get("/issues/table")
    assert res.status_code == 200
    assert "Błąd autoryzacji sesji" in res.text
    assert "Nowy widok raportów" in res.text
    assert "Poprawa nawigacji" not in res.text

    # 1b. status=ALL shows closed ones too
    res = await client.get("/issues/table?status=ALL")
    assert "Poprawa nawigacji" in res.text

    # 2. /issues/table?status=OPEN
    res = await client.get("/issues/table?status=OPEN")
    assert res.status_code == 200
    assert "Błąd autoryzacji sesji" in res.text
    assert "Nowy widok raportów" in res.text
    assert "Poprawa nawigacji" not in res.text

    # 3. /issues/table?type_id=1
    res = await client.get("/issues/table?type_id=1&status=ALL")
    assert res.status_code == 200
    assert "Błąd autoryzacji sesji" in res.text
    assert "Poprawa nawigacji" in res.text
    assert "Nowy widok raportów" not in res.text

    # 4. /issues/table?tag_id=<valid id>
    tag_id = i1.tags[0].id
    res = await client.get(f"/issues/table?tag_id={tag_id}")
    assert res.status_code == 200
    assert "Błąd autoryzacji sesji" in res.text
    assert "Nowy widok raportów" not in res.text

    # 5. /issues/table?assignee_id=<valid id>
    res = await client.get(f"/issues/table?assignee_id={regular_user.id}&status=ALL")
    assert res.status_code == 200
    assert "Nowy widok raportów" in res.text
    assert "Poprawa nawigacji" in res.text
    assert "Błąd autoryzacji sesji" not in res.text

    # 6. /issues/table?assignee_id=-1 (unassigned)
    res = await client.get("/issues/table?assignee_id=-1")
    assert res.status_code == 200
    assert "Błąd autoryzacji sesji" in res.text
    assert "Nowy widok raportów" not in res.text
    assert "Poprawa nawigacji" not in res.text

    # 7. /issues/table?reporter_id=<valid id>
    res = await client.get(f"/issues/table?reporter_id={admin_user.id}")
    assert res.status_code == 200
    assert "Nowy widok raportów" in res.text
    assert "Błąd autoryzacji sesji" not in res.text

    # 8. search works
    res = await client.get("/issues/table?search=nawigacji&status=ALL")
    assert res.status_code == 200
    assert "Poprawa nawigacji" in res.text
    assert "Nowy widok raportów" not in res.text

    # 9. combinations of filters with AND semantics
    res = await client.get(f"/issues/table?status=OPEN&type_id=1&assignee_id=-1")
    assert res.status_code == 200
    assert "Błąd autoryzacji sesji" in res.text
    assert "Nowy widok raportów" not in res.text
    assert "Poprawa nawigacji" not in res.text


@pytest.mark.asyncio
async def test_no_none_rendered_in_templates(
    client: AsyncClient,
    test_db: AsyncSession,
    regular_user: User
):
    set_auth_cookie(client, regular_user)

    # GET /issues with no query parameters
    res = await client.get("/issues")
    assert res.status_code == 200
    assert 'value="None"' not in res.text
    assert 'value=""' in res.text

    # GET /issues/table with no query parameters
    res_tbl = await client.get("/issues/table")
    assert res_tbl.status_code == 200
    assert "search=None" not in res_tbl.text


@pytest.mark.asyncio
async def test_pagination_preserves_filters_and_omits_empty_params(
    client: AsyncClient,
    test_db: AsyncSession,
    regular_user: User
):
    set_auth_cookie(client, regular_user)

    # Create 25 issues with status OPEN and type_id=1 to trigger pagination (> 20 items)
    for idx in range(1, 26):
        await IssueService.create_issue(
            test_db,
            title=f"Bug testowy {idx}",
            issue_type_id=1,
            reporter=regular_user
        )

    # Request page 1 with status=OPEN and type_id=1
    res = await client.get("/issues/table?status=OPEN&type_id=1")
    assert res.status_code == 200
    assert "Strona <strong>1</strong> z <strong>2</strong>" in res.text

    # Verify pagination button contains active filters
    assert "status=OPEN" in res.text
    assert "type_id=1" in res.text
    assert "page=2" in res.text

    # Verify empty filters are omitted from pagination links
    assert "tag_id=" not in res.text
    assert "assignee_id=" not in res.text
    assert "reporter_id=" not in res.text
    assert "search=" not in res.text

