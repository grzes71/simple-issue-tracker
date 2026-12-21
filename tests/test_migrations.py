import os
import asyncio
import tempfile
from pathlib import Path
import pytest
from alembic.config import Config
from alembic import command
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy import select
from httpx import AsyncClient, ASGITransport

from app.main import app, lifespan
from app.core.database import get_db
from app.core.init_db import init_db
from app.models.user import User
from app.models.issue_type import IssueType

@pytest.mark.asyncio
async def test_alembic_migrations_lifecycle_from_empty_db():
    """
    Verifies that Alembic migrations run cleanly against an empty database
    from base to head, can downgrade to base, and upgrade back to head.
    Then verifies that init_db works on the migrated database.
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "migration_test.db"
        async_url = f"sqlite+aiosqlite:///{db_path}"

        alembic_cfg = Config("alembic.ini")
        alembic_cfg.set_main_option("sqlalchemy.url", async_url)

        # 1. Upgrade from empty database to head
        await asyncio.to_thread(command.upgrade, alembic_cfg, "head")

        # 2. Verify schema works with AsyncSession and init_db seeds data
        engine = create_async_engine(async_url, echo=False)
        async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

        async with async_session() as session:
            await init_db(session)

            # Check admin created
            user_res = await session.execute(select(User))
            users = user_res.scalars().all()
            assert len(users) == 1
            assert users[0].is_admin is True

            # Check default issue types created
            types_res = await session.execute(select(IssueType))
            types = types_res.scalars().all()
            assert len(types) >= 3

        await engine.dispose()

        # 3. Downgrade to base
        await asyncio.to_thread(command.downgrade, alembic_cfg, "base")

        # 4. Re-upgrade to head to confirm clean re-run
        await asyncio.to_thread(command.upgrade, alembic_cfg, "head")

@pytest.mark.asyncio
async def test_app_startup_and_requests_after_migrations():
    """
    Verifies that starting the FastAPI application after Alembic migrations have run
    works cleanly without calling Base.metadata.create_all().
    """
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "app_startup_test.db"
        async_url = f"sqlite+aiosqlite:///{db_path}"

        alembic_cfg = Config("alembic.ini")
        alembic_cfg.set_main_option("sqlalchemy.url", async_url)

        # Run migrations first (standard deployment flow)
        await asyncio.to_thread(command.upgrade, alembic_cfg, "head")

        engine = create_async_engine(async_url, echo=False)
        async_session = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

        # Dependency override to use this migrated DB
        async def override_get_db():
            async with async_session() as session:
                yield session

        app.dependency_overrides[get_db] = override_get_db

        # Test lifespan startup
        async with lifespan(app):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                # Health check should return 200
                res_health = await client.get("/health")
                assert res_health.status_code == 200
                assert res_health.json()["status"] == "ok"

                # Login page should return 200
                res_login = await client.get("/login")
                assert res_login.status_code == 200

        app.dependency_overrides.clear()
        await engine.dispose()


def test_migration_renames_default_issue_types_to_polish():
    import sqlite3
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "rename_test.db"
        cfg = Config("alembic.ini")
        cfg.set_main_option("sqlalchemy.url", f"sqlite+aiosqlite:///{db_path}")
        command.upgrade(cfg, "0002_add_attachments")

        con = sqlite3.connect(db_path)
        # Seeded English types, plus a user-made "Zadanie" that must not be duplicated
        con.executemany(
            "INSERT INTO issue_types (name, description, is_active, created_at, updated_at) "
            "VALUES (?, '', 1, '2026-01-01', '2026-01-01')",
            [("Bug",), ("Feature",), ("Task",), ("Zadanie",)],
        )
        con.commit()

        command.upgrade(cfg, "head")
        names = {r[0] for r in con.execute("SELECT name FROM issue_types")}
        assert names == {"Błąd", "Funkcja", "Task", "Zadanie"}

        command.downgrade(cfg, "0002_add_attachments")
        names = {r[0] for r in con.execute("SELECT name FROM issue_types")}
        assert {"Bug", "Feature"} <= names
        con.close()
