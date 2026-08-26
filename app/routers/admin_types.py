from typing import Optional
from fastapi import APIRouter, Request, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.config import settings
from app.core.security import generate_csrf_token
from app.models.user import User
from app.services.issue_type_service import IssueTypeService, IssueTypeServiceException
from app.routers.deps import get_current_admin_user, verify_csrf_dependency

router = APIRouter(prefix="/admin/types", tags=["admin-types"])

def _get_csrf(request: Request) -> str:
    session_token = request.cookies.get(settings.SESSION_COOKIE_NAME, "")
    return generate_csrf_token(session_token) if session_token else ""

@router.get("", response_class=HTMLResponse)
async def list_types_admin(
    request: Request,
    message: Optional[str] = None,
    error: Optional[str] = None,
    current_user: User = Depends(get_current_admin_user),
    db: AsyncSession = Depends(get_db)
):
    issue_types = await IssueTypeService.list_all(db)
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="admin/issue_types.html",
        context={
            "current_user": current_user,
            "active_page": "admin_types",
            "csrf_token": _get_csrf(request),
            "issue_types": issue_types,
            "message": message,
            "error": error
        }
    )

@router.post("")
async def create_type_admin(
    request: Request,
    name: str = Form(...),
    description: Optional[str] = Form(None),
    current_user: User = Depends(get_current_admin_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    try:
        await IssueTypeService.create_type(db, name=name, description=description)
        return RedirectResponse(
            url="/admin/types?message=Typ+zgłoszenia+został+utworzony",
            status_code=status.HTTP_302_FOUND
        )
    except IssueTypeServiceException as exc:
        issue_types = await IssueTypeService.list_all(db)
        templates = request.app.state.templates
        return templates.TemplateResponse(
            request=request,
            name="admin/issue_types.html",
            context={
                "current_user": current_user,
                "active_page": "admin_types",
                "csrf_token": _get_csrf(request),
                "issue_types": issue_types,
                "error": str(exc)
            },
            status_code=status.HTTP_400_BAD_REQUEST
        )

@router.post("/{type_id}/toggle-active")
async def toggle_type_active(
    type_id: int,
    current_user: User = Depends(get_current_admin_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    try:
        issue_type = await IssueTypeService.toggle_active(db, type_id)
        action_name = "aktywowany" if issue_type.is_active else "dezaktywowany"
        return RedirectResponse(
            url=f"/admin/types?message=Typ+zgłoszenia+został+{action_name}",
            status_code=status.HTTP_302_FOUND
        )
    except IssueTypeServiceException as exc:
        return RedirectResponse(
            url=f"/admin/types?error={exc}",
            status_code=status.HTTP_302_FOUND
        )
