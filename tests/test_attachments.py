import io
import os
import pytest
from PIL import Image
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.security import create_user_session_token
from app.core.config import settings
from app.models.user import User
from app.models.attachment import Attachment
from app.services.issue_service import IssueService
from app.services.attachment_service import AttachmentService
from app.services.storage_service import StorageService

def set_auth_cookie(client: AsyncClient, user: User):
    token = create_user_session_token(user)
    client.cookies.set(settings.SESSION_COOKIE_NAME, token)

def create_dummy_png_bytes(width=100, height=80, color="red") -> bytes:
    img = Image.new("RGB", (width, height), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()

@pytest.mark.asyncio
async def test_upload_single_and_multiple_files_to_issue(
    client: AsyncClient,
    regular_user: User,
    test_db: AsyncSession
):
    set_auth_cookie(client, regular_user)
    png_bytes = create_dummy_png_bytes(200, 150, "blue")
    txt_bytes = b"Sample log content error line 1\nerror line 2"

    files = [
        ("files", ("screenshot.png", png_bytes, "image/png")),
        ("files", ("error.log", txt_bytes, "text/plain")),
    ]
    data = {
        "title": "Zgłoszenie z załącznikami",
        "issue_type_id": "1",
        "description": "Opis problemu"
    }

    response = await client.post(
        "/issues/new",
        data=data,
        files=files,
        follow_redirects=False
    )
    assert response.status_code == 302
    issue_id = int(response.headers["location"].split("/")[-1])

    # Check issue and attachments
    issue = await IssueService.get_by_id(test_db, issue_id)
    assert issue is not None
    assert len(issue.attachments) == 2

    att_img = next(a for a in issue.attachments if a.original_filename == "screenshot.png")
    assert att_img.is_image is True
    assert att_img.thumbnail_path is not None
    assert att_img.uploaded_by_id == regular_user.id
    assert att_img.issue_id == issue.id
    assert att_img.comment_id is None

    # Check physical thumbnail file exists
    thumb_path = StorageService.get_absolute_path(att_img.thumbnail_path)
    assert thumb_path.exists() is True

    att_log = next(a for a in issue.attachments if a.original_filename == "error.log")
    assert att_log.is_image is False
    assert att_log.thumbnail_path is None
    assert att_log.file_size == len(txt_bytes)

@pytest.mark.asyncio
async def test_upload_attachments_to_comment_and_isolation(
    client: AsyncClient,
    regular_user: User,
    second_user: User,
    test_db: AsyncSession
):
    set_auth_cookie(client, regular_user)
    issue = await IssueService.create_issue(
        test_db,
        title="Test Comment Attachments",
        issue_type_id=1,
        reporter=regular_user
    )
    assert len((await IssueService.get_by_id(test_db, issue.id)).attachments) == 0

    # second_user adds comment with attachment
    set_auth_cookie(client, second_user)
    pdf_bytes = b"%PDF-1.4 sample pdf document header and content"
    files = [("files", ("report.pdf", pdf_bytes, "application/pdf"))]
    data = {"content": "Komentarz z raportem PDF"}

    comment_res = await client.post(
        f"/issues/{issue.id}/comments",
        data=data,
        files=files
    )
    assert comment_res.status_code == 200
    assert "report.pdf" in comment_res.text

    # Verify database state & isolation
    refreshed_issue = await IssueService.get_by_id(test_db, issue.id)
    assert len(refreshed_issue.attachments) == 0  # Issue itself has no attachments
    assert len(refreshed_issue.comments) == 1
    assert len(refreshed_issue.comments[0].attachments) == 1

    comment_att = refreshed_issue.comments[0].attachments[0]
    assert comment_att.original_filename == "report.pdf"
    assert comment_att.comment_id == refreshed_issue.comments[0].id
    assert comment_att.issue_id is None
    assert comment_att.uploaded_by_id == second_user.id

@pytest.mark.asyncio
async def test_upload_forbidden_extension_rejected(
    client: AsyncClient,
    regular_user: User
):
    set_auth_cookie(client, regular_user)
    malicious_bytes = b"MZ\x90\x00\x03\x00\x00\x00"
    files = [("files", ("virus.exe", malicious_bytes, "application/x-msdownload"))]
    data = {
        "title": "Próba uploadu exe",
        "issue_type_id": "1",
        "description": "Opis"
    }

    response = await client.post("/issues/new", data=data, files=files, follow_redirects=False)
    assert response.status_code == 400
    assert "Niedozwolony typ pliku" in response.text

@pytest.mark.asyncio
async def test_upload_size_limit_exceeded(
    client: AsyncClient,
    regular_user: User
):
    set_auth_cookie(client, regular_user)
    # Temporarily set small limit
    original_limit = settings.MAX_UPLOAD_SIZE
    try:
        settings.MAX_UPLOAD_SIZE = 100 # 100 bytes max
        big_content = b"A" * 500
        files = [("files", ("big.txt", big_content, "text/plain"))]
        data = {
            "title": "Za duży plik",
            "issue_type_id": "1",
            "description": "Opis"
        }
        response = await client.post("/issues/new", data=data, files=files, follow_redirects=False)
        assert response.status_code == 400
        assert "przekracza limit" in response.text
    finally:
        settings.MAX_UPLOAD_SIZE = original_limit

@pytest.mark.asyncio
async def test_download_and_view_endpoints(
    client: AsyncClient,
    regular_user: User,
    test_db: AsyncSession
):
    set_auth_cookie(client, regular_user)
    png_bytes = create_dummy_png_bytes(120, 90, "green")
    
    issue = await IssueService.create_issue(test_db, title="Test Download", issue_type_id=1, reporter=regular_user)
    
    # Upload directly via service
    upload_file = AttachmentService
    atts = await AttachmentService.upload_for_issue(
        test_db,
        issue.id,
        [type("MockUpload", (), {"filename": "diagram.png", "read": lambda self=None: png_bytes, "content_type": "image/png"})()],
        regular_user
    )
    att = atts[0]

    # 1. Download endpoint
    res_dl = await client.get(f"/attachments/{att.id}/download")
    assert res_dl.status_code == 200
    assert res_dl.headers["content-disposition"].startswith("attachment")
    assert "diagram.png" in res_dl.headers["content-disposition"]
    assert res_dl.content == png_bytes

    # 2. Thumbnail endpoint
    res_thumb = await client.get(f"/attachments/{att.id}/thumbnail")
    assert res_thumb.status_code == 200
    assert res_thumb.headers["content-type"] == "image/webp"
    assert len(res_thumb.content) > 0

    # 3. View endpoint (inline)
    res_view = await client.get(f"/attachments/{att.id}/view")
    assert res_view.status_code == 200
    assert res_view.headers["content-disposition"].startswith("inline")

@pytest.mark.asyncio
async def test_attachment_delete_permissions_and_physical_cleanup(
    client: AsyncClient,
    regular_user: User,
    second_user: User,
    admin_user: User,
    test_db: AsyncSession
):
    set_auth_cookie(client, regular_user)
    png_bytes = create_dummy_png_bytes(50, 50, "yellow")
    issue = await IssueService.create_issue(test_db, title="Test Delete", issue_type_id=1, reporter=regular_user)

    atts = await AttachmentService.upload_for_issue(
        test_db,
        issue.id,
        [type("MockUpload", (), {"filename": "delete_me.png", "read": lambda self=None: png_bytes, "content_type": "image/png"})()],
        regular_user
    )
    att = atts[0]

    original_file = StorageService.get_absolute_path(att.storage_path)
    thumb_file = StorageService.get_absolute_path(att.thumbnail_path)
    assert original_file.exists() is True
    assert thumb_file.exists() is True

    # 1. second_user cannot delete regular_user's attachment
    set_auth_cookie(client, second_user)
    res_unauth = await client.delete(f"/attachments/{att.id}")
    assert res_unauth.status_code in (400, 403)
    assert original_file.exists() is True

    # 2. Admin CAN delete regular_user's attachment
    set_auth_cookie(client, admin_user)
    res_admin = await client.delete(f"/attachments/{att.id}")
    assert res_admin.status_code == 200

    # Verify physical file and thumbnail deleted
    assert original_file.exists() is False
    assert thumb_file.exists() is False

    # Verify DB record deleted
    deleted_att = await AttachmentService.get_by_id(test_db, att.id)
    assert deleted_att is None
