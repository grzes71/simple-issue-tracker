from typing import Optional, List
from fastapi import APIRouter, Request, Depends, Form, File, UploadFile, HTTPException, status, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.config import settings
from app.core.security import generate_csrf_token
from app.models.user import User
from app.models.issue import IssueStatus
from app.services.issue_service import IssueService, IssueServiceException
from app.services.issue_type_service import IssueTypeService
from app.services.user_service import UserService
from app.services.tag_service import TagService
from app.services.attachment_service import AttachmentService, AttachmentServiceException
from app.routers.deps import get_current_active_user, verify_csrf_dependency

router = APIRouter(tags=["issues"])

def _get_csrf(request: Request) -> str:
    session_token = request.cookies.get(settings.SESSION_COOKIE_NAME, "")
    return generate_csrf_token(session_token) if session_token else ""

@router.get("/", response_class=RedirectResponse)
async def root():
    return RedirectResponse(url="/issues", status_code=status.HTTP_302_FOUND)

@router.get("/issues", response_class=HTMLResponse)
async def list_issues_view(
    request: Request,
    search: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    type_id: Optional[int] = Query(None),
    tag_id: Optional[int] = Query(None),
    assignee_id: Optional[int] = Query(None),
    reporter_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    issues, total_count, total_pages = await IssueService.list_issues(
        db, search=search, status=status, type_id=type_id,
        tag_id=tag_id, assignee_id=assignee_id, reporter_id=reporter_id,
        page=page, page_size=20
    )

    issue_types = await IssueTypeService.list_all(db)
    tags = await TagService.list_all(db)
    users = await UserService.list_all(db)

    templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="issues/list.html",
        context={
            "current_user": current_user,
            "active_page": "issues",
            "csrf_token": _get_csrf(request),
            "issues": issues,
            "total_count": total_count,
            "total_pages": total_pages,
            "current_page": page,
            "search": search,
            "status": status,
            "type_id": str(type_id) if type_id else "",
            "tag_id": str(tag_id) if tag_id else "",
            "assignee_id": str(assignee_id) if assignee_id else "",
            "reporter_id": str(reporter_id) if reporter_id else "",
            "issue_types": issue_types,
            "tags": tags,
            "users": users
        }
    )

@router.get("/issues/table", response_class=HTMLResponse)
async def list_issues_table_partial(
    request: Request,
    search: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    type_id: Optional[int] = Query(None),
    tag_id: Optional[int] = Query(None),
    assignee_id: Optional[int] = Query(None),
    reporter_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    issues, total_count, total_pages = await IssueService.list_issues(
        db, search=search, status=status, type_id=type_id,
        tag_id=tag_id, assignee_id=assignee_id, reporter_id=reporter_id,
        page=page, page_size=20
    )

    templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="issues/_table.html",
        context={
            "current_user": current_user,
            "issues": issues,
            "total_count": total_count,
            "total_pages": total_pages,
            "current_page": page,
            "search": search,
            "status": status,
            "type_id": str(type_id) if type_id else "",
            "tag_id": str(tag_id) if tag_id else "",
            "assignee_id": str(assignee_id) if assignee_id else "",
            "reporter_id": str(reporter_id) if reporter_id else "",
        }
    )

@router.get("/issues/new", response_class=HTMLResponse)
async def new_issue_form(
    request: Request,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    active_types = await IssueTypeService.list_active(db)
    active_users = await UserService.list_active(db)

    templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="issues/form.html",
        context={
            "current_user": current_user,
            "active_page": "issues",
            "csrf_token": _get_csrf(request),
            "is_edit": False,
            "issue": None,
            "active_types": active_types,
            "active_users": active_users
        }
    )

@router.post("/issues/new")
async def create_issue_post(
    request: Request,
    title: str = Form(...),
    issue_type_id: int = Form(...),
    description: Optional[str] = Form(None),
    assignee_id: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),
    files: List[UploadFile] = File(default=[]),
    current_user: User = Depends(get_current_active_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    parsed_assignee = int(assignee_id) if assignee_id and assignee_id.strip() else None
    try:
        issue = await IssueService.create_issue(
            db,
            title=title,
            issue_type_id=issue_type_id,
            reporter=current_user,
            description=description,
            assignee_id=parsed_assignee,
            raw_tags=tags
        )
        if files:
            await AttachmentService.upload_for_issue(db, issue.id, files, current_user)

        return RedirectResponse(url=f"/issues/{issue.id}", status_code=status.HTTP_302_FOUND)
    except (IssueServiceException, AttachmentServiceException) as exc:
        active_types = await IssueTypeService.list_active(db)
        active_users = await UserService.list_active(db)
        templates = request.app.state.templates
        return templates.TemplateResponse(
            request=request,
            name="issues/form.html",
            context={
                "current_user": current_user,
                "active_page": "issues",
                "csrf_token": _get_csrf(request),
                "is_edit": False,
                "issue": None,
                "active_types": active_types,
                "active_users": active_users,
                "error": str(exc),
                "form_title": title,
                "form_type_id": str(issue_type_id),
                "form_description": description,
                "form_assignee_id": assignee_id,
                "form_tags": tags
            },
            status_code=status.HTTP_400_BAD_REQUEST
        )

@router.get("/issues/{issue_id}", response_class=HTMLResponse)
async def issue_detail_view(
    request: Request,
    issue_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    issue = await IssueService.get_by_id(db, issue_id)
    if not issue:
        raise HTTPException(status_code=404, detail="Zgłoszenie nie zostało odnalezione.")

    active_users = await UserService.list_active(db)
    can_edit = IssueService.can_edit(current_user, issue)

    templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="issues/detail.html",
        context={
            "current_user": current_user,
            "active_page": "issues",
            "csrf_token": _get_csrf(request),
            "issue": issue,
            "active_users": active_users,
            "can_edit": can_edit
        }
    )

@router.get("/issues/{issue_id}/edit", response_class=HTMLResponse)
async def edit_issue_form(
    request: Request,
    issue_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    issue = await IssueService.get_by_id(db, issue_id)
    if not issue:
        raise HTTPException(status_code=404, detail="Zgłoszenie nie istnieje.")

    if not IssueService.can_edit(current_user, issue):
        raise HTTPException(status_code=403, detail="Brak uprawnień do edycji tego zgłoszenia.")

    active_types = await IssueTypeService.list_active(db)
    # Ensure current issue's type is present even if deactivated
    if issue.issue_type and issue.issue_type not in active_types:
        active_types = list(active_types) + [issue.issue_type]

    active_users = await UserService.list_active(db)
    current_tags = ", ".join([t.name for t in issue.tags])

    templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="issues/form.html",
        context={
            "current_user": current_user,
            "active_page": "issues",
            "csrf_token": _get_csrf(request),
            "is_edit": True,
            "issue": issue,
            "current_tags": current_tags,
            "active_types": active_types,
            "active_users": active_users
        }
    )

@router.post("/issues/{issue_id}/edit")
async def edit_issue_post(
    request: Request,
    issue_id: int,
    title: str = Form(...),
    issue_type_id: int = Form(...),
    description: Optional[str] = Form(None),
    assignee_id: Optional[str] = Form(None),
    tags: Optional[str] = Form(None),
    files: List[UploadFile] = File(default=[]),
    current_user: User = Depends(get_current_active_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    parsed_assignee = int(assignee_id) if assignee_id and assignee_id.strip() else None
    try:
        await IssueService.update_issue(
            db,
            issue_id=issue_id,
            current_user=current_user,
            title=title,
            issue_type_id=issue_type_id,
            description=description,
            assignee_id=parsed_assignee,
            raw_tags=tags
        )
        if files:
            await AttachmentService.upload_for_issue(db, issue_id, files, current_user)

        return RedirectResponse(url=f"/issues/{issue_id}", status_code=status.HTTP_302_FOUND)
    except (IssueServiceException, AttachmentServiceException) as exc:
        issue = await IssueService.get_by_id(db, issue_id)
        active_types = await IssueTypeService.list_active(db)
        active_users = await UserService.list_active(db)
        templates = request.app.state.templates
        return templates.TemplateResponse(
            request=request,
            name="issues/form.html",
            context={
                "current_user": current_user,
                "active_page": "issues",
                "csrf_token": _get_csrf(request),
                "is_edit": True,
                "issue": issue,
                "active_types": active_types,
                "active_users": active_users,
                "error": str(exc),
                "form_title": title,
                "form_type_id": str(issue_type_id),
                "form_description": description,
                "form_assignee_id": assignee_id,
                "form_tags": tags
            },
            status_code=status.HTTP_400_BAD_REQUEST
        )

@router.post("/issues/{issue_id}/status")
async def update_status_post(
    issue_id: int,
    status_value: str = Form(..., alias="status"),
    current_user: User = Depends(get_current_active_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    try:
        status_enum = IssueStatus(status_value.upper())
        await IssueService.update_status(db, issue_id=issue_id, new_status=status_enum, current_user=current_user)
        return RedirectResponse(url=f"/issues/{issue_id}", status_code=status.HTTP_302_FOUND)
    except (ValueError, IssueServiceException) as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.post("/issues/{issue_id}/assignee")
async def update_assignee_post(
    issue_id: int,
    assignee_id: Optional[str] = Form(None),
    current_user: User = Depends(get_current_active_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    try:
        parsed_id = int(assignee_id) if assignee_id and assignee_id.strip() else None
        await IssueService.update_assignee(db, issue_id=issue_id, assignee_id=parsed_id, current_user=current_user)
        return RedirectResponse(url=f"/issues/{issue_id}", status_code=status.HTTP_302_FOUND)
    except (ValueError, IssueServiceException) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
