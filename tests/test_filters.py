import pytest
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User
from app.services.issue_service import IssueService
from app.models.issue import IssueStatus

@pytest.mark.asyncio
async def test_multi_criteria_filtering(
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

    # Test 8: Pagination
    items_p1, count_p, total_pages = await IssueService.list_issues(test_db, page=1, page_size=2)
    assert count_p == 3
    assert total_pages == 2
    assert len(items_p1) == 2
