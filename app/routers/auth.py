from typing import Optional
from fastapi import APIRouter, Request, Depends, Form, HTTPException, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.config import settings
from app.core.security import create_user_session_token, generate_csrf_token
from app.core.rate_limit import login_limiter
from app.services.user_service import UserService
from app.routers.deps import get_optional_current_user, get_current_active_user, verify_csrf_dependency
from app.models.user import User

router = APIRouter(tags=["auth"])


def safe_next_url(next_url: Optional[str]) -> str:
    """Allow only same-site relative paths ("/issues/1"), never "//host" or "/\\host"."""
    if not next_url or not next_url.startswith("/") or next_url.startswith(("//", "/\\")):
        return "/issues"
    if any(c in next_url for c in "\r\n\t"):
        return "/issues"
    return next_url


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"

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
            "next_url": safe_next_url(next),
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
    limiter_key = f"{_client_ip(request)}|{email.strip().lower()}"
    if login_limiter.is_blocked(limiter_key):
        templates = request.app.state.templates
        return templates.TemplateResponse(
            request=request,
            name="auth/login.html",
            context={
                "error": "Zbyt wiele nieudanych prób logowania. Spróbuj ponownie za kilkanaście minut.",
                "email": email,
                "next_url": safe_next_url(next),
                "current_user": None,
                "csrf_token": ""
            },
            status_code=status.HTTP_429_TOO_MANY_REQUESTS
        )

    user = await UserService.authenticate(db, email, password)
    if not user:
        login_limiter.register_failure(limiter_key)
        templates = request.app.state.templates
        return templates.TemplateResponse(
            request=request,
            name="auth/login.html",
            context={
                "error": "Nieprawidłowy adres email lub hasło, albo konto zostało dezaktywowane.",
                "email": email,
                "next_url": safe_next_url(next),
                "current_user": None,
                "csrf_token": ""
            },
            status_code=status.HTTP_400_BAD_REQUEST
        )

    login_limiter.reset(limiter_key)

    # Valid user - create session
    token = create_user_session_token(user)
    target_url = safe_next_url(next)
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

@router.get("/profile/change-password", response_class=HTMLResponse)
@router.get("/auth/change-password", response_class=HTMLResponse)
async def change_password_page(
    request: Request,
    message: Optional[str] = None,
    error: Optional[str] = None,
    current_user: User = Depends(get_current_active_user)
):
    session_token = request.cookies.get(settings.SESSION_COOKIE_NAME, "")
    csrf_token = generate_csrf_token(session_token) if session_token else ""
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="auth/change_password.html",
        context={
            "current_user": current_user,
            "active_page": "profile",
            "csrf_token": csrf_token,
            "message": message,
            "error": error
        }
    )

@router.post("/profile/change-password")
@router.post("/auth/change-password")
async def change_password_post(
    request: Request,
    current_user: User = Depends(get_current_active_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    # Check if request is JSON or Form
    content_type = request.headers.get("content-type", "")
    is_json = "application/json" in content_type

    if is_json:
        try:
            body = await request.json()
            current_password = body.get("current_password", "")
            new_password = body.get("new_password", "")
            confirm_password = body.get("confirm_password", "")
        except Exception:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Nieprawidłowy format danych JSON.")
    else:
        form = await request.form()
        current_password = str(form.get("current_password", ""))
        new_password = str(form.get("new_password", ""))
        confirm_password = str(form.get("confirm_password", ""))

    from app.services.user_service import UserServiceException
    try:
        await UserService.change_password(
            db,
            user=current_user,
            current_password=current_password,
            new_password=new_password,
            confirm_password=confirm_password
        )
    except UserServiceException as exc:
        if is_json:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
        
        session_token = request.cookies.get(settings.SESSION_COOKIE_NAME, "")
        csrf_token = generate_csrf_token(session_token) if session_token else ""
        templates = request.app.state.templates
        return templates.TemplateResponse(
            request=request,
            name="auth/change_password.html",
            context={
                "current_user": current_user,
                "active_page": "profile",
                "csrf_token": csrf_token,
                "error": str(exc)
            },
            status_code=status.HTTP_400_BAD_REQUEST
        )

    # Re-issue refreshed session token
    new_token = create_user_session_token(current_user)

    if is_json:
        from fastapi.responses import JSONResponse
        res = JSONResponse(content={"status": "ok", "message": "Hasło zostało pomyślnie zmienione."})
        res.set_cookie(
            key=settings.SESSION_COOKIE_NAME,
            value=new_token,
            max_age=settings.SESSION_MAX_AGE,
            httponly=True,
            samesite="lax",
            secure=settings.is_production
        )
        return res

    session_token = request.cookies.get(settings.SESSION_COOKIE_NAME, "")
    csrf_token = generate_csrf_token(session_token) if session_token else ""
    templates = request.app.state.templates
    response = templates.TemplateResponse(
        request=request,
        name="auth/change_password.html",
        context={
            "current_user": current_user,
            "active_page": "profile",
            "csrf_token": csrf_token,
            "message": "Hasło zostało pomyślnie zmienione."
        }
    )
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=new_token,
        max_age=settings.SESSION_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=settings.is_production
    )
    return response

