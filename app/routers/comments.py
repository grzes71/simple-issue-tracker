from typing import List
from fastapi import APIRouter, Request, Depends, Form, File, UploadFile, HTTPException, status
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.config import settings
from app.core.security import generate_csrf_token
from app.models.user import User
from app.services.comment_service import CommentService, CommentServiceException
from app.services.attachment_service import AttachmentService, AttachmentServiceException
from app.routers.deps import get_current_active_user, verify_csrf_dependency

router = APIRouter(tags=["comments"])

def _get_csrf(request: Request) -> str:
    session_token = request.cookies.get(settings.SESSION_COOKIE_NAME, "")
    return generate_csrf_token(session_token) if session_token else ""

@router.post("/issues/{issue_id}/comments", response_class=HTMLResponse)
async def add_comment(
    request: Request,
    issue_id: int,
    content: str = Form(...),
    files: List[UploadFile] = File(default=[]),
    current_user: User = Depends(get_current_active_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    try:
        comment = await CommentService.add_comment(
            db,
            issue_id=issue_id,
            author=current_user,
            content=content
        )
        saved_comment_id = comment.id
        if files:
            await AttachmentService.upload_for_comment(db, saved_comment_id, files, current_user)

        loaded_comment = await CommentService.get_by_id(db, saved_comment_id)

        templates = request.app.state.templates
        return templates.TemplateResponse(
            request=request,
            name="issues/_comment_item.html",
            context={
                "comment": loaded_comment or comment,
                "current_user": current_user,
                "csrf_token": _get_csrf(request)
            }
        )
    except (CommentServiceException, AttachmentServiceException) as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.get("/comments/{comment_id}/view", response_class=HTMLResponse)
async def view_comment(
    request: Request,
    comment_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    comment = await CommentService.get_by_id(db, comment_id)
    if not comment:
        raise HTTPException(status_code=404, detail="Komentarz nie istnieje.")
    
    templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="issues/_comment_item.html",
        context={
            "comment": comment,
            "current_user": current_user,
            "csrf_token": _get_csrf(request)
        }
    )

@router.get("/comments/{comment_id}/edit", response_class=HTMLResponse)
async def edit_comment_view(
    request: Request,
    comment_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    comment = await CommentService.get_by_id(db, comment_id)
    if not comment:
        raise HTTPException(status_code=404, detail="Komentarz nie istnieje.")

    if not CommentService.can_modify(current_user, comment):
        raise HTTPException(status_code=403, detail="Brak uprawnień do edycji tego komentarza.")

    templates = request.app.state.templates
    return templates.TemplateResponse(
        request=request,
        name="issues/_comment_edit.html",
        context={
            "comment": comment,
            "current_user": current_user,
            "csrf_token": _get_csrf(request)
        }
    )

@router.post("/comments/{comment_id}/edit")
async def edit_comment_post(
    request: Request,
    comment_id: int,
    current_user: User = Depends(get_current_active_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    comment = await CommentService.get_by_id(db, comment_id)
    if not comment:
        raise HTTPException(status_code=404, detail="Komentarz nie istnieje.")

    if not CommentService.can_modify(current_user, comment):
        raise HTTPException(status_code=403, detail="Brak uprawnień do edycji tego komentarza.")

    content_type = request.headers.get("content-type", "")
    is_json = "application/json" in content_type

    if is_json:
        try:
            body = await request.json()
            content = body.get("content", "")
        except Exception:
            raise HTTPException(status_code=400, detail="Nieprawidłowy format danych JSON.")
    else:
        form = await request.form()
        content = str(form.get("content", ""))

    try:
        updated = await CommentService.update_comment(
            db,
            comment_id=comment_id,
            content=content,
            current_user=current_user
        )

        if is_json:
            return {
                "id": updated.id,
                "issue_id": updated.issue_id,
                "author_id": updated.author_id,
                "content": updated.content,
                "created_at": updated.created_at.isoformat(),
                "updated_at": updated.updated_at.isoformat()
            }

        templates = request.app.state.templates
        return templates.TemplateResponse(
            request=request,
            name="issues/_comment_item.html",
            context={
                "comment": updated,
                "current_user": current_user,
                "csrf_token": _get_csrf(request)
            }
        )
    except CommentServiceException as exc:
        raise HTTPException(status_code=400, detail=str(exc))

@router.delete("/comments/{comment_id}")
async def delete_comment_endpoint(
    comment_id: int,
    current_user: User = Depends(get_current_active_user),
    _csrf: bool = Depends(verify_csrf_dependency),
    db: AsyncSession = Depends(get_db)
):
    comment = await CommentService.get_by_id(db, comment_id)
    if not comment:
        raise HTTPException(status_code=404, detail="Komentarz nie istnieje.")

    if not CommentService.can_modify(current_user, comment):
        raise HTTPException(status_code=403, detail="Brak uprawnień do usunięcia tego komentarza.")

    try:
        await CommentService.delete_comment(db, comment_id=comment_id, current_user=current_user)
        return Response(content="", status_code=status.HTTP_200_OK)
    except CommentServiceException as exc:
        raise HTTPException(status_code=400, detail=str(exc))
