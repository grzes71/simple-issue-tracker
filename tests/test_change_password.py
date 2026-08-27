import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.security import create_session_token
from app.models.user import User
from app.services.user_service import UserService

def set_auth_cookie(client: AsyncClient, user: User):
    token = create_session_token({"user_id": user.id})
    client.cookies.set(settings.SESSION_COOKIE_NAME, token)

@pytest.mark.asyncio
async def test_get_change_password_page_authenticated(client: AsyncClient, regular_user: User):
    set_auth_cookie(client, regular_user)
    response = await client.get("/profile/change-password")
    assert response.status_code == 200
    assert "Zmień hasło" in response.text
    assert regular_user.email in response.text

@pytest.mark.asyncio
async def test_get_change_password_page_unauthenticated(client: AsyncClient):
    response = await client.get("/profile/change-password", follow_redirects=False)
    assert response.status_code in (302, 307)
    assert "/login" in response.headers["location"]

@pytest.mark.asyncio
async def test_change_password_success_and_login_lifecycle(
    client: AsyncClient,
    regular_user: User,
    test_db: AsyncSession
):
    set_auth_cookie(client, regular_user)
    old_password = "UserPass123!"
    new_password = "BrandNewSecurePassword2026!"

    # 1. Post valid password change (Form)
    response = await client.post(
        "/profile/change-password",
        data={
            "current_password": old_password,
            "new_password": new_password,
            "confirm_password": new_password
        }
    )
    assert response.status_code == 200
    assert "Hasło zostało pomyślnie zmienione" in response.text
    # Password or hash must not be exposed in HTML response
    assert new_password not in response.text
    assert "password_hash" not in response.text
    assert "$2b$" not in response.text

    # 2. Old password should no longer authenticate
    client.cookies.clear()
    login_old = await client.post(
        "/auth/login",
        data={"email": regular_user.email, "password": old_password}
    )
    assert login_old.status_code == 400

    # 3. New password should authenticate successfully
    login_new = await client.post(
        "/auth/login",
        data={"email": regular_user.email, "password": new_password},
        follow_redirects=False
    )
    assert login_new.status_code == 302
    assert login_new.headers["location"] == "/issues"
    assert settings.SESSION_COOKIE_NAME in login_new.cookies

@pytest.mark.asyncio
async def test_change_password_json_api_success(
    client: AsyncClient,
    second_user: User,
    test_db: AsyncSession
):
    set_auth_cookie(client, second_user)
    old_password = "AnnaPass123!"
    new_password = "SuperSecretNewPassword2026!"

    response = await client.post(
        "/profile/change-password",
        json={
            "current_password": old_password,
            "new_password": new_password,
            "confirm_password": new_password
        }
    )
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") == "ok"
    assert "pomyślnie" in data.get("message", "")
    # Check sensitive data is not in response
    assert "password" not in data or data["password"] is None
    assert "password_hash" not in data

    # Verify new login works
    client.cookies.clear()
    login_new = await client.post(
        "/auth/login",
        data={"email": second_user.email, "password": new_password},
        follow_redirects=False
    )
    assert login_new.status_code == 302

@pytest.mark.asyncio
async def test_change_password_incorrect_current_password_rejected(
    client: AsyncClient,
    regular_user: User
):
    set_auth_cookie(client, regular_user)
    response = await client.post(
        "/profile/change-password",
        data={
            "current_password": "WrongCurrentPassword123!",
            "new_password": "ValidNewPassword123!",
            "confirm_password": "ValidNewPassword123!"
        }
    )
    assert response.status_code == 400
    assert "Aktualne hasło jest nieprawidłowe" in response.text

@pytest.mark.asyncio
async def test_change_password_mismatched_confirmation_rejected(
    client: AsyncClient,
    regular_user: User
):
    set_auth_cookie(client, regular_user)
    response = await client.post(
        "/profile/change-password",
        data={
            "current_password": "UserPass123!",
            "new_password": "ValidNewPassword123!",
            "confirm_password": "DifferentConfirmationPassword123!"
        }
    )
    assert response.status_code == 400
    assert "nie są identyczne" in response.text

@pytest.mark.asyncio
async def test_change_password_policy_too_short_rejected(
    client: AsyncClient,
    regular_user: User
):
    set_auth_cookie(client, regular_user)
    response = await client.post(
        "/profile/change-password",
        data={
            "current_password": "UserPass123!",
            "new_password": "short123",
            "confirm_password": "short123"
        }
    )
    assert response.status_code == 400
    assert "co najmniej 12 znaków" in response.text

@pytest.mark.asyncio
async def test_change_password_same_as_current_rejected(
    client: AsyncClient,
    regular_user: User
):
    set_auth_cookie(client, regular_user)
    response = await client.post(
        "/profile/change-password",
        data={
            "current_password": "UserPass123!",
            "new_password": "UserPass123!",
            "confirm_password": "UserPass123!"
        }
    )
    assert response.status_code == 400
    assert "różnić się" in response.text

@pytest.mark.asyncio
async def test_change_password_unauthenticated_rejected(client: AsyncClient):
    response = await client.post(
        "/profile/change-password",
        json={
            "current_password": "AnyPassword123!",
            "new_password": "ValidNewPassword123!",
            "confirm_password": "ValidNewPassword123!"
        },
        headers={"accept": "application/json"}
    )
    assert response.status_code in (401, 307)

@pytest.mark.asyncio
async def test_user_cannot_change_another_users_password(
    client: AsyncClient,
    regular_user: User,
    second_user: User,
    test_db: AsyncSession
):
    # Logged in as regular_user, attempt to pass second_user's user_id if malicious client injected it
    set_auth_cookie(client, regular_user)
    
    response = await client.post(
        "/profile/change-password",
        json={
            "user_id": second_user.id,
            "current_password": "UserPass123!",
            "new_password": "HackedPassword12345!",
            "confirm_password": "HackedPassword12345!"
        }
    )
    assert response.status_code == 200 # changed regular_user's password

    # Verify second_user's password remains untouched
    refreshed_second_user = await UserService.get_by_id(test_db, second_user.id)
    assert refreshed_second_user is not None
    client.cookies.clear()
    
    # second_user still logs in with original password
    login_second = await client.post(
        "/auth/login",
        data={"email": second_user.email, "password": "AnnaPass123!"},
        follow_redirects=False
    )
    assert login_second.status_code == 302
