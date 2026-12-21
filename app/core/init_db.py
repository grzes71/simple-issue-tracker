import logging
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.security import hash_password
from app.models.user import User, UserRole
from app.models.issue_type import IssueType

logger = logging.getLogger(__name__)

DEFAULT_ISSUE_TYPES = [
    {"name": "Błąd", "description": "Błąd lub nieprawidłowe działanie systemu", "is_active": True},
    {"name": "Funkcja", "description": "Nowa funkcjonalność lub ulepszenie", "is_active": True},
    {"name": "Zadanie", "description": "Zadanie techniczne lub organizacyjne", "is_active": True},
]

async def init_db(session: AsyncSession) -> None:
    """
    Initializes database with default data if empty:
    1. First Administrator account from env
    2. Default Issue Types (Błąd, Funkcja, Zadanie)
    """
    # 1. Check users
    user_result = await session.execute(select(User).limit(1))
    first_user = user_result.scalars().first()
    if not first_user:
        logger.info(f"No users found. Creating initial administrator account: {settings.ADMIN_EMAIL}")
        admin = User(
            email=settings.ADMIN_EMAIL.strip().lower(),
            name=settings.ADMIN_NAME.strip(),
            password_hash=hash_password(settings.ADMIN_PASSWORD),
            role=UserRole.ADMIN,
            is_active=True
        )
        session.add(admin)
        await session.commit()
        logger.info("Administrator account created successfully.")

    # 2. Check issue types
    for it_data in DEFAULT_ISSUE_TYPES:
        type_res = await session.execute(select(IssueType).where(IssueType.name == it_data["name"]))
        existing_type = type_res.scalars().first()
        if not existing_type:
            logger.info(f"Creating default issue type: {it_data['name']}")
            issue_type = IssueType(
                name=it_data["name"],
                description=it_data["description"],
                is_active=it_data["is_active"]
            )
            session.add(issue_type)
    await session.commit()
