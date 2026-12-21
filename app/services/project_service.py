from typing import List, Optional, Sequence
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.issue import Issue
from app.models.project import Project
from app.models.tag import Tag, issue_tags
from app.services.tag_service import TagService

MAX_PROJECT_NAME_LENGTH = 100  # matches Project.name column


class ProjectServiceException(Exception):
    pass


class ProjectService:
    @staticmethod
    async def list_all(session: AsyncSession) -> Sequence[Project]:
        result = await session.execute(select(Project).order_by(Project.name.asc()))
        return result.scalars().all()

    @staticmethod
    async def get_by_id(session: AsyncSession, project_id: int) -> Optional[Project]:
        result = await session.execute(select(Project).where(Project.id == project_id))
        return result.scalars().first()

    @staticmethod
    async def _validate_name(session: AsyncSession, name: str, project_id: Optional[int] = None) -> str:
        clean_name = (name or "").strip()
        if not clean_name:
            raise ProjectServiceException("Nazwa projektu jest wymagana.")
        if len(clean_name) > MAX_PROJECT_NAME_LENGTH:
            raise ProjectServiceException(f"Nazwa projektu może mieć najwyżej {MAX_PROJECT_NAME_LENGTH} znaków.")
        result = await session.execute(select(Project).where(Project.name == clean_name))
        existing = result.scalars().first()
        if existing and existing.id != project_id:
            raise ProjectServiceException(f"Projekt '{clean_name}' już istnieje.")
        return clean_name

    @staticmethod
    async def create_project(
        session: AsyncSession, name: str, description: Optional[str] = None, raw_tags: Optional[str] = None
    ) -> Project:
        clean_name = await ProjectService._validate_name(session, name)
        project = Project(
            name=clean_name,
            description=description.strip() if description and description.strip() else None,
            allowed_tags=await TagService.get_or_create_tags(session, raw_tags),
        )
        session.add(project)
        await session.commit()
        await session.refresh(project)
        return project

    @staticmethod
    async def update_project(
        session: AsyncSession,
        project_id: int,
        name: str,
        description: Optional[str] = None,
        raw_tags: Optional[str] = None,
    ) -> Project:
        project = await ProjectService.get_by_id(session, project_id)
        if not project:
            raise ProjectServiceException("Projekt nie istnieje.")
        clean_name = await ProjectService._validate_name(session, name, project_id)

        # A tag may only be removed from the allowed list if no issue of the project uses it
        new_names = set(TagService.parse_names(raw_tags))
        removed_ids = [t.id for t in project.allowed_tags if t.name not in new_names]
        if removed_ids:
            in_use = await session.execute(
                select(Tag.name)
                .join(issue_tags, issue_tags.c.tag_id == Tag.id)
                .join(Issue, Issue.id == issue_tags.c.issue_id)
                .where(Issue.project_id == project_id, Tag.id.in_(removed_ids))
                .distinct()
                .order_by(Tag.name)
            )
            used = list(in_use.scalars().all())
            if used:
                raise ProjectServiceException(
                    "Nie można usunąć tagów używanych przez zgłoszenia projektu: " + ", ".join(used) + "."
                )

        project.name = clean_name
        project.description = description.strip() if description and description.strip() else None
        project.allowed_tags = await TagService.get_or_create_tags(session, raw_tags)
        await session.commit()
        await session.refresh(project)
        return project

    @staticmethod
    def disallowed_tags(project: Project, tag_names: List[str]) -> List[str]:
        allowed = {t.name for t in project.allowed_tags}
        return [name for name in tag_names if name not in allowed]
