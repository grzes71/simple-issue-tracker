from typing import Optional
from urllib.parse import urlencode
from fastapi import APIRouter, Request, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.config import settings
from app.core.security import generate_csrf_token
from app.models.user import User
from app.services.project_service import ProjectService, ProjectServiceException
from app.routers.deps import get_current_admin_user, verify_csrf_dependency

router = APIRouter(prefix="/admin/projects", tags=["admin-projects"])


def _get_csrf(request: Request) -> str:
    session_token = request.cookies.get(settings.SESSION_COOKIE_NAME, "")
    return generate_csrf_token(session_token) if session_token else ""


async def _render(request: Request, db: AsyncSession, current_user: User, status_code: int = 200, **extra):
    return request.app.state.templates.TemplateResponse(
        request=request,
        name="admin/projects.html",
        context={
            "current_user": current_user,
            "active_page": "admin_projects",
            "csrf_token": _get_csrf(request),
            "projects": await ProjectService.list_all(db),
            **extra,
        },
        status_code=status_code,
    )


@router.get("", response_class=HTMLResponse)
async def list_projects_admin(
    request: Request,
    message: Optional[str] = None,
    error: Optional[str] = None,
    current_user: User = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db)
):
    return await _render(request, db, current_user, message=message, error=error)


@router.post("")
async def create_project_admin(
    request: Request,
    name: str = Form(...),
    description: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),
    current_user: User = Depends(get_current_admin_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    try:
        await ProjectService.create_project(db, name=name, description=description, raw_tags=tags)
    except ProjectServiceException as exc:
        return await _render(
            request, db, current_user, status_code=status.HTTP_400_BAD_REQUEST, error=str(exc),
            form_name=name, form_description=description, form_tags=tags,
        )
    return RedirectResponse(url="/admin/projects?" + urlencode({"message": "Projekt został utworzony."}),
                            status_code=status.HTTP_302_FOUND)


@router.post("/{project_id}")
async def update_project_admin(
    project_id: int,
    name: str = Form(...),
    description: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),
    current_user: User = Depends(get_current_admin_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    try:
        project = await ProjectService.update_project(db, project_id, name=name, description=description, raw_tags=tags)
        query = {"message": f"Zapisano projekt {project.name}."}
    except ProjectServiceException as exc:
        query = {"error": str(exc)}
    return RedirectResponse(url="/admin/projects?" + urlencode(query), status_code=status.HTTP_302_FOUND)
