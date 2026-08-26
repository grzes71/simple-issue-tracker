import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.models.user import User

@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, regular_user: User):
    response = await client.post(
        "/auth/login",
        data={"email": "user@test.com", "password": "UserPass123!"},
        follow_redirects=False
    )
    assert response.status_code == 302
    assert response.headers["location"] == "/issues"
    assert settings.SESSION_COOKIE_NAME in response.cookies

@pytest.mark.asyncio
async def test_login_invalid_password(client: AsyncClient, regular_user: User):
    response = await client.post(
        "/auth/login",
        data={"email": "user@test.com", "password": "WrongPassword"},
        follow_redirects=False
    )
    assert response.status_code == 400
    assert "Nieprawidłowy adres email lub hasło" in response.text
    assert settings.SESSION_COOKIE_NAME not in response.cookies

@pytest.mark.asyncio
async def test_login_inactive_user_blocked(client: AsyncClient, inactive_user: User):
    response = await client.post(
        "/auth/login",
        data={"email": "inactive@test.com", "password": "Pass123!"},
        follow_redirects=False
    )
    assert response.status_code == 400
    assert settings.SESSION_COOKIE_NAME not in response.cookies

@pytest.mark.asyncio
async def test_logout(client: AsyncClient):
    response = await client.post("/auth/logout", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/login"
