import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import Settings, settings
from app.core.security import create_session_token, create_user_session_token, hash_password
from app.models.user import User
from app.services.issue_service import IssueService
from app.services.attachment_service import AttachmentService


def set_auth_cookie(client: AsyncClient, user: User):
    client.cookies.set(settings.SESSION_COOKIE_NAME, create_user_session_token(user))


def mock_upload(filename: str, content: bytes, content_type: str):
    return type("MockUpload", (), {"filename": filename, "read": lambda self=None: content, "content_type": content_type})()


async def upload_one(test_db: AsyncSession, user: User, filename: str, content: bytes, content_type: str):
    issue = await IssueService.create_issue(test_db, title="XSS test", issue_type_id=1, reporter=user)
    atts = await AttachmentService.upload_for_issue(test_db, issue.id, [mock_upload(filename, content, content_type)], user)
    return issue, atts[0]


# --- K1: stored XSS through attachments ---------------------------------------

@pytest.mark.asyncio
async def test_client_content_type_is_ignored(client: AsyncClient, regular_user: User, test_db: AsyncSession):
    set_auth_cookie(client, regular_user)
    _, att = await upload_one(test_db, regular_user, "notes.txt", b"<script>alert(1)</script>", "text/html")
    assert att.content_type == "text/plain"

    res = await client.get(f"/attachments/{att.id}/view")
    assert res.status_code == 200
    assert res.headers["content-type"].startswith("text/plain")
    assert res.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in res.headers["content-security-policy"]


@pytest.mark.asyncio
async def test_svg_is_never_rendered_inline(client: AsyncClient, regular_user: User, test_db: AsyncSession):
    set_auth_cookie(client, regular_user)
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    _, att = await upload_one(test_db, regular_user, "logo.svg", svg, "image/svg+xml")

    res = await client.get(f"/attachments/{att.id}/view")
    assert res.status_code == 200
    assert res.headers["content-disposition"].startswith("attachment")
    assert "sandbox" in res.headers["content-security-policy"]


@pytest.mark.asyncio
async def test_legacy_attachment_with_stored_html_type_is_not_inline(
    client: AsyncClient, regular_user: User, test_db: AsyncSession
):
    """Rows saved before the fix may hold a client-sent text/html type."""
    set_auth_cookie(client, regular_user)
    _, att = await upload_one(test_db, regular_user, "report.dat", b"<script>alert(1)</script>", "text/html")
    att.content_type = "text/html"
    await test_db.commit()

    res = await client.get(f"/attachments/{att.id}/view")
    assert not res.headers["content-type"].startswith("text/html")
    assert res.headers["content-disposition"].startswith("attachment")


@pytest.mark.asyncio
async def test_missing_attachment_file_returns_404(client: AsyncClient, regular_user: User, test_db: AsyncSession):
    set_auth_cookie(client, regular_user)
    _, att = await upload_one(test_db, regular_user, "gone.txt", b"data", "text/plain")
    att.storage_path = "00/00/does-not-exist.txt"
    await test_db.commit()

    res = await client.get(f"/attachments/{att.id}/download")
    assert res.status_code == 404


@pytest.mark.asyncio
async def test_filename_cannot_break_out_of_onclick(client: AsyncClient, regular_user: User, test_db: AsyncSession):
    import io
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (10, 10)).save(buf, format="PNG")
    set_auth_cookie(client, regular_user)
    issue, _ = await upload_one(test_db, regular_user, "x');alert(1);('.png", buf.getvalue(), "image/png")

    res = await client.get(f"/issues/{issue.id}")
    assert res.status_code == 200
    # The file name is only ever placed in a data attribute, never inside JavaScript code
    assert "openLightbox(this.dataset.lightboxUrl, this.dataset.lightboxCaption)" in res.text
    assert "openLightbox('/attachments" not in res.text


# --- W1: open redirect after login ------------------------------------------

@pytest.mark.asyncio
@pytest.mark.parametrize("next_url", ["//evil.example", "/\\evil.example", "https://evil.example", "evil"])
async def test_login_rejects_external_next(client: AsyncClient, regular_user: User, next_url: str):
    res = await client.post(
        "/auth/login",
        data={"email": "user@test.com", "password": "UserPass123!", "next": next_url},
        follow_redirects=False,
    )
    assert res.status_code == 302
    assert res.headers["location"] == "/issues"


@pytest.mark.asyncio
async def test_login_keeps_internal_next(client: AsyncClient, regular_user: User):
    res = await client.post(
        "/auth/login",
        data={"email": "user@test.com", "password": "UserPass123!", "next": "/issues/5"},
        follow_redirects=False,
    )
    assert res.headers["location"] == "/issues/5"


# --- W2: brute-force throttling -----------------------------------------------

@pytest.mark.asyncio
async def test_login_is_throttled_after_repeated_failures(client: AsyncClient, regular_user: User):
    for _ in range(5):
        res = await client.post("/auth/login", data={"email": "user@test.com", "password": "wrong"})
        assert res.status_code == 400

    # Even the correct password is refused while the account is throttled
    res = await client.post(
        "/auth/login",
        data={"email": "user@test.com", "password": "UserPass123!"},
        follow_redirects=False,
    )
    assert res.status_code == 429


@pytest.mark.asyncio
async def test_successful_login_resets_failures(client: AsyncClient, regular_user: User):
    for _ in range(4):
        await client.post("/auth/login", data={"email": "user@test.com", "password": "wrong"})
    res = await client.post(
        "/auth/login", data={"email": "user@test.com", "password": "UserPass123!"}, follow_redirects=False
    )
    assert res.status_code == 302
    for _ in range(4):
        res = await client.post("/auth/login", data={"email": "user@test.com", "password": "wrong"})
        assert res.status_code == 400


# --- W3: sessions are invalidated by a password change ------------------------

@pytest.mark.asyncio
async def test_password_change_invalidates_old_sessions(client: AsyncClient, regular_user: User, test_db: AsyncSession):
    old_token = create_user_session_token(regular_user)
    client.cookies.set(settings.SESSION_COOKIE_NAME, old_token)
    assert (await client.get("/issues")).status_code == 200

    regular_user.password_hash = hash_password("BrandNewPassword123!")
    await test_db.commit()

    res = await client.get("/issues", follow_redirects=False)
    assert res.status_code in (302, 307)
    assert res.headers["location"].startswith("/login")


@pytest.mark.asyncio
async def test_token_without_password_fingerprint_is_rejected(client: AsyncClient, regular_user: User):
    client.cookies.set(settings.SESSION_COOKIE_NAME, create_session_token({"user_id": regular_user.id}))
    res = await client.get("/issues", follow_redirects=False)
    assert res.status_code in (302, 307)


# --- K4: production refuses default secrets -----------------------------------

def test_production_rejects_default_secrets():
    with pytest.raises(ValueError):
        Settings(_env_file=None, ENVIRONMENT="production")


def test_production_accepts_custom_secrets():
    s = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        SECRET_KEY="x" * 48,
        ADMIN_PASSWORD="a-unique-long-password",
    )
    assert s.is_production
