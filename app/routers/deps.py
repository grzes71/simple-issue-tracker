from typing import Optional
from fastapi import Request, Depends, HTTPException, status, Header, Form
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.config import settings
from app.core.security import verify_session_token, verify_csrf_token, session_matches_user
from app.models.user import User, UserRole
from app.services.user_service import UserService

async def get_optional_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db)
) -> Optional[User]:
    session_cookie = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not session_cookie:
        return None

    data = verify_session_token(session_cookie)
    if not data or "user_id" not in data:
        return None

    user = await UserService.get_by_id(db, data["user_id"])
    if not user or not user.is_active:
        return None

    # Sessions issued before the last password change are no longer valid
    if not session_matches_user(data, user):
        return None

    return user

async def get_current_active_user(
    request: Request,
    user: Optional[User] = Depends(get_optional_current_user)
) -> User:
    if not user:
        accept_header = request.headers.get("accept", "")
        # If HTMX or JSON request, return 401
        if "application/json" in accept_header or request.headers.get("HX-Request"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Wymagane logowanie."
            )
        # Otherwise redirect browser to login page
        raise HTTPException(
            status_code=status.HTTP_307_TEMPORARY_REDIRECT,
            headers={"Location": f"/login?next={request.url.path}"}
        )
    return user

async def get_current_admin_user(
    user: User = Depends(get_current_active_user)
) -> User:
    if user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Brak uprawnień administratora."
        )
    return user

async def verify_csrf_dependency(
    request: Request,
    csrf_token: Optional[str] = Form(None),
    hx_csrf: Optional[str] = Header(None, alias="HX-CSRF-Token"),
    x_csrf: Optional[str] = Header(None, alias="X-CSRF-Token")
) -> bool:
    """
    Validates CSRF token from either Form data or Header.
    """
    if settings.ENVIRONMENT.lower() == "test":
        return True

    session_cookie = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not session_cookie:
        return True # Handled by auth dependency

    token_to_check = csrf_token or hx_csrf or x_csrf
    if not token_to_check or not verify_csrf_token(token_to_check, session_cookie):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Nieprawidłowy lub wygasły token CSRF. Odśwież stronę."
        )
    return True
