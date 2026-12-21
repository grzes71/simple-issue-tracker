from typing import Optional, List, Tuple, Sequence, Any
from datetime import datetime, timezone
import math
from sqlalchemy import select, func, and_, or_, distinct
from sqlalchemy.orm import joinedload, selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.issue import Issue, IssueStatus
from app.models.issue_type import IssueType
from app.models.user import User, UserRole
from app.models.tag import Tag, issue_tags
from app.models.comment import Comment
from app.services.tag_service import TagService
from app.services.issue_type_service import IssueTypeService
from app.services.project_service import ProjectService

MAX_TITLE_LENGTH = 255  # matches Issue.title column

# List filters beyond single statuses
STATUS_ACTIVE = "ACTIVE"  # OPEN + IN_PROGRESS, the default view
STATUS_ALL = "ALL"
SORT_NEWEST = "newest"
SORT_UPDATED = "updated"


class IssueServiceException(Exception):
    pass

class IssueService:
    @staticmethod
    def can_edit(user: User, issue: Issue) -> bool:
        if not user or not user.is_active:
            return False
        if user.role == UserRole.ADMIN:
            return True
        return issue.reporter_id == user.id

    @staticmethod
    async def _resolve_tags(session: AsyncSession, project, raw_tags):
        """Tags for an issue; with a project only its allowed tags are accepted."""
        if project is not None:
            not_allowed = ProjectService.disallowed_tags(project, TagService.parse_names(raw_tags))
            if not_allowed:
                allowed = ", ".join(t.name for t in project.allowed_tags) or "brak"
                raise IssueServiceException(
                    f"Tagi spoza projektu '{project.name}': {', '.join(not_allowed)}. Dozwolone: {allowed}."
                )
        return await TagService.get_or_create_tags(session, raw_tags)

    @staticmethod
    def can_change_status(user: User, issue: Issue) -> bool:
        """Reporter, assignee and admins may move an issue between statuses."""
        if IssueService.can_edit(user, issue):
            return True
        return bool(user and user.is_active and issue.assignee_id == user.id)

    @staticmethod
    def can_assign(user: User) -> bool:
        return bool(user and user.is_active and user.role == UserRole.ADMIN)

    @staticmethod
    async def get_by_id(session: AsyncSession, issue_id: int) -> Optional[Issue]:
        query = (
            select(Issue)
            .where(Issue.id == issue_id)
            .options(
                joinedload(Issue.issue_type),
                joinedload(Issue.reporter),
                joinedload(Issue.assignee),
                selectinload(Issue.tags),
                selectinload(Issue.attachments),
                selectinload(Issue.comments).joinedload(Comment.author),
                selectinload(Issue.comments).selectinload(Comment.attachments)
            )
            .execution_options(populate_existing=True)
        )
        result = await session.execute(query)
        return result.scalars().first()

    @staticmethod
    async def create_issue(
        session: AsyncSession,
        title: str,
        issue_type_id: int,
        reporter: User,
        description: Optional[str] = None,
        assignee_id: Optional[int] = None,
        raw_tags: Optional[str | List[str]] = None,
        project_id: Optional[int] = None
    ) -> Issue:
        if not reporter or not reporter.is_active:
            raise IssueServiceException("Nieaktywny użytkownik nie może tworzyć zgłoszeń.")
        
        clean_title = title.strip() if title else ""
        if not clean_title:
            raise IssueServiceException("Tytuł zgłoszenia jest wymagany.")
        if len(clean_title) > MAX_TITLE_LENGTH:
            raise IssueServiceException(f"Tytuł może mieć najwyżej {MAX_TITLE_LENGTH} znaków.")

        issue_type = await IssueTypeService.get_by_id(session, issue_type_id)
        if not issue_type or not issue_type.is_active:
            raise IssueServiceException("Wybrany typ zgłoszenia nie istnieje lub jest nieaktywny.")

        if assignee_id:
            assignee_res = await session.execute(select(User).where(User.id == assignee_id))
            assignee = assignee_res.scalars().first()
            if not assignee or not assignee.is_active:
                raise IssueServiceException("Przypisany użytkownik nie istnieje lub jest nieaktywny.")

        project = None
        if project_id:
            project = await ProjectService.get_by_id(session, project_id)
            if not project:
                raise IssueServiceException("Wybrany projekt nie istnieje.")

        tags = await IssueService._resolve_tags(session, project, raw_tags)

        issue = Issue(
            title=clean_title,
            description=description.strip() if description else None,
            issue_type_id=issue_type_id,
            status=IssueStatus.OPEN,
            reporter_id=reporter.id,
            assignee_id=assignee_id if assignee_id else None,
            project_id=project.id if project else None,
            tags=tags
        )
        session.add(issue)
        await session.commit()
        await session.refresh(issue)
        return issue

    @staticmethod
    async def update_issue(
        session: AsyncSession,
        issue_id: int,
        current_user: User,
        title: str,
        issue_type_id: int,
        description: Optional[str] = None,
        assignee_id: Optional[int] = None,
        raw_tags: Optional[str | List[str]] = None,
        project_id: Optional[int] = None
    ) -> Issue:
        issue = await IssueService.get_by_id(session, issue_id)
        if not issue:
            raise IssueServiceException("Zgłoszenie nie istnieje.")

        if not IssueService.can_edit(current_user, issue):
            raise IssueServiceException("Brak uprawnień do edycji tego zgłoszenia.")

        clean_title = title.strip() if title else ""
        if not clean_title:
            raise IssueServiceException("Tytuł zgłoszenia jest wymagany.")
        if len(clean_title) > MAX_TITLE_LENGTH:
            raise IssueServiceException(f"Tytuł może mieć najwyżej {MAX_TITLE_LENGTH} znaków.")

        # Check issue type exists
        issue_type = await IssueTypeService.get_by_id(session, issue_type_id)
        if not issue_type:
            raise IssueServiceException("Wybrany typ zgłoszenia nie istnieje.")
        # If type is changing and new type is inactive
        if issue.issue_type_id != issue_type_id and not issue_type.is_active:
            raise IssueServiceException("Nie można zmienić typu na nieaktywny.")

        # The project can be chosen once; after that it is fixed.
        # project_id=None means "no change" (a locked field is not submitted by the form).
        project = issue.project
        if project_id and project_id != issue.project_id:
            if issue.project_id is not None:
                raise IssueServiceException("Projektu zgłoszenia nie można zmienić po jego przypisaniu.")
            project = await ProjectService.get_by_id(session, project_id)
            if not project:
                raise IssueServiceException("Wybrany projekt nie istnieje.")

        tags = await IssueService._resolve_tags(session, project, raw_tags)

        issue.title = clean_title
        issue.project_id = project.id if project else None
        issue.description = description.strip() if description else None
        issue.issue_type_id = issue_type_id
        issue.tags = tags

        # Only admins are allowed to modify assignee during issue edit
        if current_user.role == UserRole.ADMIN:
            if assignee_id:
                assignee_res = await session.execute(select(User).where(User.id == assignee_id))
                assignee = assignee_res.scalars().first()
                if not assignee or not assignee.is_active:
                    raise IssueServiceException("Przypisany użytkownik nie istnieje lub jest nieaktywny.")
                issue.assignee_id = assignee_id
            else:
                issue.assignee_id = None
        # For non-admin reporter, assignee_id remains untouched

        # reporter_id, created_at, status, closed_at are preserved
        issue.updated_at = datetime.now(timezone.utc)

        await session.commit()
        await session.refresh(issue)
        return issue

    @staticmethod
    async def update_status(
        session: AsyncSession,
        issue_id: int,
        new_status: IssueStatus,
        current_user: User
    ) -> Issue:
        issue = await IssueService.get_by_id(session, issue_id)
        if not issue:
            raise IssueServiceException("Zgłoszenie nie istnieje.")

        if not IssueService.can_change_status(current_user, issue):
            raise IssueServiceException("Brak uprawnień do zmiany statusu tego zgłoszenia.")

        valid_transitions = {
            IssueStatus.OPEN: [IssueStatus.IN_PROGRESS, IssueStatus.CLOSED],
            IssueStatus.IN_PROGRESS: [IssueStatus.OPEN, IssueStatus.CLOSED],
            IssueStatus.CLOSED: [IssueStatus.OPEN, IssueStatus.IN_PROGRESS]
        }

        if issue.status != new_status:
            allowed = valid_transitions.get(issue.status, [])
            if new_status not in allowed:
                raise IssueServiceException(f"Niedozwolone przejście ze statusu {issue.status.value} do {new_status.value}.")

            issue.status = new_status
            issue.updated_at = datetime.now(timezone.utc)
            if new_status == IssueStatus.CLOSED:
                issue.closed_at = datetime.now(timezone.utc)
            else:
                issue.closed_at = None

            await session.commit()
            await session.refresh(issue)

        return issue

    @staticmethod
    async def update_assignee(
        session: AsyncSession,
        issue_id: int,
        assignee_id: Optional[int],
        current_user: User
    ) -> Issue:
        issue = await IssueService.get_by_id(session, issue_id)
        if not issue:
            raise IssueServiceException("Zgłoszenie nie istnieje.")

        if not IssueService.can_assign(current_user):
            raise IssueServiceException("Brak uprawnień do zmiany osoby przypisanej.")

        if assignee_id:
            assignee_res = await session.execute(select(User).where(User.id == assignee_id))
            assignee = assignee_res.scalars().first()
            if not assignee or not assignee.is_active:
                raise IssueServiceException("Przypisany użytkownik nie istnieje lub jest nieaktywny.")
            issue.assignee_id = assignee_id
        else:
            issue.assignee_id = None

        issue.updated_at = datetime.now(timezone.utc)
        await session.commit()
        await session.refresh(issue)
        return issue

    @staticmethod
    async def list_issues(
        session: AsyncSession,
        search: Optional[str] = None,
        status: Optional[str] = None,
        type_id: Optional[int] = None,
        tag_id: Optional[int] = None,
        assignee_id: Optional[int] = None,
        reporter_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 20,
        sort: str = SORT_NEWEST,
        project_id: Optional[int] = None
    ) -> Tuple[Sequence[Issue], int, int]:
        """
        Returns (issues, total_count, total_pages) with multi-criteria AND filtering.
        status: a single IssueStatus value, STATUS_ACTIVE (open + in progress) or STATUS_ALL.
        """
        conditions = []

        if search and search.strip():
            # Treat % and _ typed by the user literally, not as LIKE wildcards
            escaped = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            search_term = f"%{escaped}%"
            conditions.append(
                or_(
                    Issue.title.ilike(search_term, escape="\\"),
                    Issue.description.ilike(search_term, escape="\\")
                )
            )

        status_value = (status or "").strip().upper()
        if status_value == STATUS_ACTIVE:
            conditions.append(Issue.status.in_([IssueStatus.OPEN, IssueStatus.IN_PROGRESS]))
        elif status_value and status_value != STATUS_ALL:
            try:
                conditions.append(Issue.status == IssueStatus(status_value))
            except ValueError:
                pass

        if type_id is not None and type_id > 0:
            conditions.append(Issue.issue_type_id == type_id)

        if assignee_id is not None:
            if assignee_id == -1:  # -1 represents unassigned
                conditions.append(Issue.assignee_id.is_(None))
            elif assignee_id > 0:
                conditions.append(Issue.assignee_id == assignee_id)

        if reporter_id is not None and reporter_id > 0:
            conditions.append(Issue.reporter_id == reporter_id)

        if project_id is not None:
            if project_id == -1:  # -1 represents "no project"
                conditions.append(Issue.project_id.is_(None))
            elif project_id > 0:
                conditions.append(Issue.project_id == project_id)

        if tag_id is not None and tag_id > 0:
            conditions.append(
                Issue.id.in_(
                    select(issue_tags.c.issue_id).where(issue_tags.c.tag_id == tag_id)
                )
            )

        # Count total
        count_query = select(func.count(distinct(Issue.id)))
        if conditions:
            count_query = count_query.where(and_(*conditions))
        total_count = (await session.execute(count_query)).scalar_one()

        total_pages = max(1, math.ceil(total_count / page_size)) if total_count > 0 else 1
        page = max(1, min(page, total_pages))
        offset = (page - 1) * page_size

        # Fetch items
        query = (
            select(Issue)
            .options(
                joinedload(Issue.issue_type),
                joinedload(Issue.reporter),
                joinedload(Issue.assignee),
                joinedload(Issue.project),
                selectinload(Issue.tags)
            )
            .order_by(*(
                (Issue.updated_at.desc(), Issue.id.desc()) if sort == SORT_UPDATED else (Issue.id.desc(),)
            ))
            .offset(offset)
            .limit(page_size)
        )
        if conditions:
            query = query.where(and_(*conditions))

        result = await session.execute(query)
        issues = result.scalars().all()

        return issues, total_count, total_pages
