from typing import Optional, List
from urllib.parse import urlencode
from fastapi import APIRouter, Request, Depends, Form, File, UploadFile, HTTPException, status, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.config import settings
from app.core.security import generate_csrf_token
from app.models.user import User
from app.models.issue import IssueStatus
from app.services.issue_service import IssueService, IssueServiceException, STATUS_ACTIVE, SORT_NEWEST, SORT_UPDATED
from app.services.issue_type_service import IssueTypeService
from app.services.user_service import UserService
from app.services.tag_service import TagService
from app.services.project_service import ProjectService
from app.services.attachment_service import AttachmentService, AttachmentServiceException
from app.routers.deps import get_current_active_user, verify_csrf_dependency

router = APIRouter(tags=["issues"])

def _parse_optional_id(value) -> Optional[int]:
    """Form/JSON id field: empty means None, anything non-numeric is a 400, not a 500."""
    if value is None or str(value).strip() == "":
        return None
    try:
        return int(str(value).strip())
    except ValueError:
        raise HTTPException(status_code=400, detail="Nieprawidłowy identyfikator użytkownika.")


def _get_csrf(request: Request) -> str:
    session_token = request.cookies.get(settings.SESSION_COOKIE_NAME, "")
    return generate_csrf_token(session_token) if session_token else ""

@router.get("/", response_class=RedirectResponse)
async def root():
    return RedirectResponse(url="/issues", status_code=status.HTTP_302_FOUND)

async def _issue_list_context(
    db: AsyncSession,
    search: Optional[str],
    status: Optional[str],
    type_id: Optional[int],
    tag_id: Optional[int],
    assignee_id: Optional[int],
    reporter_id: Optional[int],
    sort: Optional[str],
    page: int,
    project_id: Optional[int] = None,
) -> dict:
    status = status or STATUS_ACTIVE  # closed issues are hidden unless asked for
    sort = sort if sort in (SORT_NEWEST, SORT_UPDATED) else SORT_NEWEST
    issues, total_count, total_pages = await IssueService.list_issues(
        db, search=search, status=status, type_id=type_id,
        tag_id=tag_id, assignee_id=assignee_id, reporter_id=reporter_id,
        page=page, page_size=20, sort=sort, project_id=project_id
    )
    filters = {
        "search": search or "",
        "status": status,
        "type_id": str(type_id) if type_id is not None else "",
        "tag_id": str(tag_id) if tag_id is not None else "",
        "assignee_id": str(assignee_id) if assignee_id is not None else "",
        "reporter_id": str(reporter_id) if reporter_id is not None else "",
        "sort": sort,
        "project_id": str(project_id) if project_id is not None else "",
    }
    return {
        "issues": issues,
        "total_count": total_count,
        "total_pages": total_pages,
        "current_page": page,
        # Properly encoded query string for pagination links
        "filter_query": urlencode({k: v for k, v in filters.items() if v}),
        **filters,
    }


@router.get("/issues", response_class=HTMLResponse)
async def list_issues_view(
    request: Request,
    search: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    type_id: Optional[int] = Query(None),
    tag_id: Optional[int] = Query(None),
    assignee_id: Optional[int] = Query(None),
    reporter_id: Optional[int] = Query(None),
    sort: Optional[str] = Query(None),
    project_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    context = await _issue_list_context(db, search, status, type_id, tag_id, assignee_id, reporter_id, sort, page, project_id)
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="issues/list.html",
        context={
            "current_user": current_user,
            "active_page": "issues",
            "csrf_token": _get_csrf(request),
            "issue_types": await IssueTypeService.list_all(db),
            "tags": await TagService.list_all(db),
            "users": await UserService.list_all(db),
            "projects": await ProjectService.list_all(db),
            **context,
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
    sort: Optional[str] = Query(None),
    project_id: Optional[int] = Query(None),
    page: int = Query(1, ge=1),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    context = await _issue_list_context(db, search, status, type_id, tag_id, assignee_id, reporter_id, sort, page, project_id)
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="issues/_table.html",
        context={"current_user": current_user, **context}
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
            "active_users": active_users,
            "projects": await ProjectService.list_all(db)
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
    project_id: Optional[str] = Form(None),
    files: List[UploadFile] = File(default=[]),
    current_user: User = Depends(get_current_active_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    parsed_assignee = _parse_optional_id(assignee_id)
    parsed_project = _parse_optional_id(project_id)
    try:
        issue = await IssueService.create_issue(
            db,
            title=title,
            issue_type_id=issue_type_id,
            reporter=current_user,
            description=description,
            assignee_id=parsed_assignee,
            raw_tags=tags,
            project_id=parsed_project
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
                "projects": await ProjectService.list_all(db),
                "error": str(exc),
                "form_title": title,
                "form_type_id": str(issue_type_id),
                "form_description": description,
                "form_assignee_id": assignee_id,
                "form_project_id": project_id or "",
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
            "can_edit": can_edit,
            "can_change_status": IssueService.can_change_status(current_user, issue),
            "can_assign": IssueService.can_assign(current_user)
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
            "active_users": active_users,
            "projects": await ProjectService.list_all(db)
        }
    )

@router.post("/issues/{issue_id}/edit")
async def edit_issue_post(
    request: Request,
    issue_id: int,
    current_user: User = Depends(get_current_active_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    issue = await IssueService.get_by_id(db, issue_id)
    if not issue:
        raise HTTPException(status_code=404, detail="Zgłoszenie nie istnieje.")

    if not IssueService.can_edit(current_user, issue):
        raise HTTPException(status_code=403, detail="Brak uprawnień do edycji tego zgłoszenia.")

    content_type = request.headers.get("content-type", "")
    is_json = "application/json" in content_type

    if is_json:
        try:
            body = await request.json()
            title = body.get("title", "")
            issue_type_id = int(body.get("issue_type_id", issue.issue_type_id))
            description = body.get("description")
            assignee_id_val = body.get("assignee_id")
            parsed_assignee = _parse_optional_id(assignee_id_val)
            parsed_project = _parse_optional_id(body.get("project_id"))
            tags = body.get("tags")
            files = []
        except Exception:
            raise HTTPException(status_code=400, detail="Nieprawidłowy format danych JSON.")
    else:
        form = await request.form()
        title = str(form.get("title", ""))
        try:
            issue_type_id = int(form.get("issue_type_id", issue.issue_type_id))
        except (ValueError, TypeError):
            issue_type_id = issue.issue_type_id
        description = form.get("description")
        if description is not None:
            description = str(description)
        assignee_id_str = form.get("assignee_id")
        parsed_assignee = _parse_optional_id(assignee_id_str)
        parsed_project = _parse_optional_id(form.get("project_id"))
        tags = form.get("tags")
        if tags is not None:
            tags = str(tags)
        files = form.getlist("files") if "files" in form else []

    try:
        updated_issue = await IssueService.update_issue(
            db,
            issue_id=issue_id,
            current_user=current_user,
            title=title,
            issue_type_id=issue_type_id,
            description=description,
            assignee_id=parsed_assignee,
            raw_tags=tags,
            project_id=parsed_project
        )
        if files:
            valid_files = [f for f in files if isinstance(f, UploadFile) and f.filename]
            if valid_files:
                await AttachmentService.upload_for_issue(db, issue_id, valid_files, current_user)

        if is_json:
            return {
                "id": updated_issue.id,
                "title": updated_issue.title,
                "description": updated_issue.description,
                "issue_type_id": updated_issue.issue_type_id,
                "status": updated_issue.status.value,
                "project_id": updated_issue.project_id,
                "reporter_id": updated_issue.reporter_id,
                "assignee_id": updated_issue.assignee_id,
                "created_at": updated_issue.created_at.isoformat(),
                "updated_at": updated_issue.updated_at.isoformat()
            }

        return RedirectResponse(url=f"/issues/{issue_id}", status_code=status.HTTP_302_FOUND)
    except (IssueServiceException, AttachmentServiceException) as exc:
        if is_json:
            raise HTTPException(status_code=400, detail=str(exc))

        active_types = await IssueTypeService.list_active(db)
        if issue.issue_type and issue.issue_type not in active_types:
            active_types = list(active_types) + [issue.issue_type]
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
                "projects": await ProjectService.list_all(db),
                "error": str(exc),
                "form_title": title,
                "form_type_id": str(issue_type_id),
                "form_description": description,
                "form_assignee_id": str(parsed_assignee) if parsed_assignee else "",
                "form_project_id": str(parsed_project) if parsed_project else "",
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
        parsed_id = _parse_optional_id(assignee_id)
        await IssueService.update_assignee(db, issue_id=issue_id, assignee_id=parsed_id, current_user=current_user)
        return RedirectResponse(url=f"/issues/{issue_id}", status_code=status.HTTP_302_FOUND)
    except (ValueError, IssueServiceException) as exc:
        raise HTTPException(status_code=400, detail=str(exc))
