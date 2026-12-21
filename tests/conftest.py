import asyncio
import pytest
import pytest_asyncio
from typing import AsyncGenerator
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession

from app.main import app
from app.core.database import Base, get_db
from app.core.security import hash_password, create_session_token
from app.core.config import settings
from app.models.user import User, UserRole
from app.models.issue_type import IssueType

settings.ENVIRONMENT = "test"
TEST_DB_URL = "sqlite+aiosqlite:///:memory:"

@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()

@pytest_asyncio.fixture(scope="function")
async def test_db() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine(TEST_DB_URL, echo=False)
    async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        # Seed default issue types
        session.add_all([
            IssueType(name="Bug", description="Błąd w systemie", is_active=True),
            IssueType(name="Feature", description="Nowa funkcja", is_active=True),
            IssueType(name="Task", description="Zadanie", is_active=True),
            IssueType(name="InactiveType", description="Nieaktywny", is_active=False),
        ])
        await session.commit()
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()

@pytest_asyncio.fixture(scope="function")
async def admin_user(test_db: AsyncSession) -> User:
    admin = User(
        email="admin@test.com",
        name="Admin Testowy",
        password_hash=hash_password("AdminPass123!"),
        role=UserRole.ADMIN,
        is_active=True
    )
    test_db.add(admin)
    await test_db.commit()
    await test_db.refresh(admin)
    return admin

@pytest_asyncio.fixture(scope="function")
async def regular_user(test_db: AsyncSession) -> User:
    user = User(
        email="user@test.com",
        name="Jan Użytkownik",
        password_hash=hash_password("UserPass123!"),
        role=UserRole.USER,
        is_active=True
    )
    test_db.add(user)
    await test_db.commit()
    await test_db.refresh(user)
    return user

@pytest_asyncio.fixture(scope="function")
async def second_user(test_db: AsyncSession) -> User:
    user = User(
        email="anna@test.com",
        name="Anna Nowak",
        password_hash=hash_password("AnnaPass123!"),
        role=UserRole.USER,
        is_active=True
    )
    test_db.add(user)
    await test_db.commit()
    await test_db.refresh(user)
    return user

@pytest_asyncio.fixture(scope="function")
async def inactive_user(test_db: AsyncSession) -> User:
    user = User(
        email="inactive@test.com",
        name="Nieaktywny Jan",
        password_hash=hash_password("Pass123!"),
        role=UserRole.USER,
        is_active=False
    )
    test_db.add(user)
    await test_db.commit()
    await test_db.refresh(user)
    return user

@pytest_asyncio.fixture(scope="function")
async def client(test_db: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield test_db

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def reset_login_limiter():
    from app.core.rate_limit import login_limiter
    login_limiter.reset()
    yield
    login_limiter.reset()
