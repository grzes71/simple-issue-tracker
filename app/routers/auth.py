from typing import Optional
from fastapi import APIRouter, Request, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.config import settings
from app.core.security import create_session_token, generate_csrf_token
from app.services.user_service import UserService
from app.routers.deps import get_optional_current_user
from app.models.user import User

router = APIRouter(tags=["auth"])

@router.get("/login", response_class=HTMLResponse)
async def login_page(
    request: Request,
    current_user: Optional[User] = Depends(get_optional_current_user),
    next: Optional[str] = "/issues"
):
    if current_user:
        return RedirectResponse(url="/issues", status_code=status.HTTP_302_FOUND)
    
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="auth/login.html",
        context={
            "next_url": next or "/issues",
            "current_user": None,
            "csrf_token": ""
        }
    )

@router.post("/auth/login")
async def login_post(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    next: Optional[str] = Form("/issues"),
    db: AsyncSession = Depends(get_db)
):
    user = await UserService.authenticate(db, email, password)
    if not user:
        templates = request.app.state.templates
        return templates.TemplateResponse(
            request=request,
            name="auth/login.html",
            context={
                "error": "Nieprawidłowy adres email lub hasło, albo konto zostało dezaktywowane.",
                "email": email,
                "next_url": next or "/issues",
                "current_user": None,
                "csrf_token": ""
            },
            status_code=status.HTTP_400_BAD_REQUEST
        )

    # Valid user - create session
    token = create_session_token({"user_id": user.id})
    target_url = next if next and next.startswith("/") else "/issues"
    response = RedirectResponse(url=target_url, status_code=status.HTTP_302_FOUND)
    
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=token,
        max_age=settings.SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=settings.is_production
    )
    return response

@router.post("/auth/logout")
async def logout():
    response = RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    response.delete_cookie(settings.SESSION_COOKIE_NAME)
    return response
