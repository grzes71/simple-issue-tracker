from typing import Sequence, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.issue_type import IssueType

class IssueTypeServiceException(Exception):
    pass

class IssueTypeService:
    @staticmethod
    async def list_all(session: AsyncSession) -> Sequence[IssueType]:
        result = await session.execute(select(IssueType).order_by(IssueType.id.asc()))
        return result.scalars().all()

    @staticmethod
    async def list_active(session: AsyncSession) -> Sequence[IssueType]:
        result = await session.execute(
            select(IssueType).where(IssueType.is_active == True).order_by(IssueType.name.asc())
        )
        return result.scalars().all()

    @staticmethod
    async def get_by_id(session: AsyncSession, type_id: int) -> Optional[IssueType]:
        result = await session.execute(select(IssueType).where(IssueType.id == type_id))
        return result.scalars().first()

    @staticmethod
    async def get_by_name(session: AsyncSession, name: str) -> Optional[IssueType]:
        result = await session.execute(select(IssueType).where(IssueType.name == name.strip()))
        return result.scalars().first()

    @staticmethod
    async def create_type(session: AsyncSession, name: str, description: Optional[str] = None) -> IssueType:
        clean_name = name.strip()
        if not clean_name:
            raise IssueTypeServiceException("Nazwa typu zgłoszenia jest wymagana.")
        existing = await IssueTypeService.get_by_name(session, clean_name)
        if existing:
            raise IssueTypeServiceException(f"Typ zgłoszenia '{clean_name}' już istnieje.")
        
        issue_type = IssueType(
            name=clean_name,
            description=description.strip() if description else None,
            is_active=True
        )
        session.add(issue_type)
        await session.commit()
        await session.refresh(issue_type)
        return issue_type

    @staticmethod
    async def update_type(
        session: AsyncSession,
        type_id: int,
        name: str,
        description: Optional[str] = None
    ) -> IssueType:
        issue_type = await IssueTypeService.get_by_id(session, type_id)
        if not issue_type:
            raise IssueTypeServiceException("Typ zgłoszenia nie istnieje.")
        
        clean_name = name.strip()
        if not clean_name:
            raise IssueTypeServiceException("Nazwa typu zgłoszenia jest wymagana.")
            
        existing = await IssueTypeService.get_by_name(session, clean_name)
        if existing and existing.id != type_id:
            raise IssueTypeServiceException(f"Typ zgłoszenia '{clean_name}' już istnieje.")
        
        issue_type.name = clean_name
        issue_type.description = description.strip() if description else None
        await session.commit()
        await session.refresh(issue_type)
        return issue_type

    @staticmethod
    async def toggle_active(session: AsyncSession, type_id: int) -> IssueType:
        issue_type = await IssueTypeService.get_by_id(session, type_id)
        if not issue_type:
            raise IssueTypeServiceException("Typ zgłoszenia nie istnieje.")
        
        issue_type.is_active = not issue_type.is_active
        await session.commit()
        await session.refresh(issue_type)
        return issue_type
