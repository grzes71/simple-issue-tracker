import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import create_session_token
from app.core.config import settings
from app.models.user import User, UserRole
from app.services.user_service import UserService
from app.services.issue_type_service import IssueTypeService

def set_auth_cookie(client: AsyncClient, user: User):
    token = create_session_token({"user_id": user.id})
    client.cookies.set(settings.SESSION_COOKIE_NAME, token)

@pytest.mark.asyncio
async def test_admin_access_control(client: AsyncClient, regular_user: User):
    set_auth_cookie(client, regular_user)
    response = await client.get("/admin/users")
    assert response.status_code == 403

@pytest.mark.asyncio
async def test_admin_user_management_and_last_admin_protection(
    client: AsyncClient,
    admin_user: User,
    regular_user: User,
    test_db: AsyncSession
):
    set_auth_cookie(client, admin_user)

    # 1. Admin creates a new user
    res = await client.post(
        "/admin/users",
        data={
            "name": "Nowy Pracownik",
            "email": "nowy@firma.pl",
            "password": "Password123!",
            "role": "user"
        },
        follow_redirects=False
    )
    assert res.status_code == 302
    created = await UserService.get_by_email(test_db, "nowy@firma.pl")
    assert created is not None
    assert created.name == "Nowy Pracownik"

    # 2. Admin deactivates regular_user
    res_deact = await client.post(f"/admin/users/{regular_user.id}/toggle-active", follow_redirects=False)
    assert res_deact.status_code == 302
    user_after = await UserService.get_by_id(test_db, regular_user.id)
    assert user_after.is_active is False

    # 3. Admin tries to deactivate THEMSELVES (only 1 active admin in system) -> should fail
    res_last_admin = await client.post(f"/admin/users/{admin_user.id}/toggle-active", follow_redirects=False)
    assert res_last_admin.status_code == 302
    assert "error=" in res_last_admin.headers["location"]
    admin_after = await UserService.get_by_id(test_db, admin_user.id)
    assert admin_after.is_active is True

    # 4. Admin tries to demote THEMSELVES to regular user -> should fail
    res_demote = await client.post(f"/admin/users/{admin_user.id}/role", data={"role": "user"}, follow_redirects=False)
    assert res_demote.status_code == 302
    assert "error=" in res_demote.headers["location"]
    admin_after_demote = await UserService.get_by_id(test_db, admin_user.id)
    assert admin_after_demote.role == UserRole.ADMIN

@pytest.mark.asyncio
async def test_admin_issue_type_management(
    client: AsyncClient,
    admin_user: User,
    test_db: AsyncSession
):
    set_auth_cookie(client, admin_user)

    # 1. Create new issue type
    res = await client.post(
        "/admin/types",
        data={"name": "Hotfix", "description": "Krytyczna poprawka na produkcji"},
        follow_redirects=False
    )
    assert res.status_code == 302
    hotfix = await IssueTypeService.get_by_name(test_db, "Hotfix")
    assert hotfix is not None
    assert hotfix.is_active is True

    # 2. Toggle active
    res_toggle = await client.post(f"/admin/types/{hotfix.id}/toggle-active", follow_redirects=False)
    assert res_toggle.status_code == 302
    hotfix_after = await IssueTypeService.get_by_id(test_db, hotfix.id)
    assert hotfix_after.is_active is False
