from typing import Optional
from urllib.parse import urlencode
from fastapi import APIRouter, Request, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.config import settings
from app.core.security import generate_csrf_token
from app.models.user import User, UserRole
from app.services.user_service import UserService, UserServiceException
from app.routers.deps import get_current_admin_user, verify_csrf_dependency

router = APIRouter(prefix="/admin/users", tags=["admin-users"])

def _get_csrf(request: Request) -> str:
    session_token = request.cookies.get(settings.SESSION_COOKIE_NAME, "")
    return generate_csrf_token(session_token) if session_token else ""

@router.get("", response_class=HTMLResponse)
async def list_users_admin(
    request: Request,
    message: Optional[str] = None,
    error: Optional[str] = None,
    current_user: User = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db)
):
    users = await UserService.list_all(db)
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="admin/users.html",
        context={
            "current_user": current_user,
            "active_page": "admin_users",
            "csrf_token": _get_csrf(request),
            "users": users,
            "message": message,
            "error": error
        }
    )

@router.post("")
async def create_user_admin(
    request: Request,
    email: str = Form(...),
    name: str = Form(...),
    password: str = Form(...),
    role: str = Form("user"),
    current_user: User = Depends(get_current_admin_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    try:
        user_role = UserRole(role.lower())
        await UserService.create_user(
            db,
            email=email,
            name=name,
            password=password,
            role=user_role
        )
        return RedirectResponse(
            url="/admin/users?message=Użytkownik+został+pomyślnie+utworzony",
            status_code=status.HTTP_302_FOUND
        )
    except (ValueError, UserServiceException) as exc:
        users = await UserService.list_all(db)
        templates = request.app.state.templates
        return templates.TemplateResponse(
            request=request,
            name="admin/users.html",
            context={
                "current_user": current_user,
                "active_page": "admin_users",
                "csrf_token": _get_csrf(request),
                "users": users,
                "error": str(exc)
            },
            status_code=status.HTTP_400_BAD_REQUEST
        )

@router.post("/{user_id}/toggle-active")
async def toggle_user_active(
    request: Request,
    user_id: int,
    current_user: User = Depends(get_current_admin_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    try:
        user = await UserService.toggle_active(db, user_id)
        action_name = "aktywowany" if user.is_active else "dezaktywowany"
        return RedirectResponse(
            url=f"/admin/users?message=Użytkownik+został+{action_name}",
            status_code=status.HTTP_302_FOUND
        )
    except UserServiceException as exc:
        return RedirectResponse(
            url=f"/admin/users?error={exc}",
            status_code=status.HTTP_302_FOUND
        )

@router.post("/{user_id}/role")
async def update_user_role(
    request: Request,
    user_id: int,
    role: str = Form(...),
    current_user: User = Depends(get_current_admin_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    try:
        user_role = UserRole(role.lower())
        await UserService.update_role(db, user_id, user_role)
        return RedirectResponse(
            url="/admin/users?message=Rola+użytkownika+została+zmieniona",
            status_code=status.HTTP_302_FOUND
        )
    except (ValueError, UserServiceException) as exc:
        return RedirectResponse(
            url=f"/admin/users?error={exc}",
            status_code=status.HTTP_302_FOUND
        )

@router.post("/{user_id}/password")
async def reset_user_password(
    user_id: int,
    new_password: str = Form(...),
    current_user: User = Depends(get_current_admin_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    try:
        user = await UserService.admin_reset_password(db, user_id, new_password)
        query = {"message": f"Ustawiono nowe hasło dla {user.name}. Przekaż je użytkownikowi; może je zmienić w profilu."}
    except UserServiceException as exc:
        query = {"error": str(exc)}
    return RedirectResponse(url=f"/admin/users?{urlencode(query)}", status_code=status.HTTP_302_FOUND)
