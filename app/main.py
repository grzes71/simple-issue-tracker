from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request, status
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse, HTMLResponse
from fastapi.exception_handlers import http_exception_handler
from starlette.exceptions import HTTPException as StarletteHTTPException
from app.core.config import settings
from app.core.database import engine, Base, AsyncSessionLocal
from app.core.init_db import init_db
from app.core.markdown import render_markdown
from app.routers import auth, issues, comments, admin_users, admin_types, admin_projects, health, attachments

BASE_DIR = Path(__file__).resolve().parent

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: seed initial data (database schema is managed solely by Alembic migrations)
    try:
        async with AsyncSessionLocal() as session:
            await init_db(session)
    except Exception as exc:
        import logging
        logging.getLogger("uvicorn.error").warning("Database init_db skipped (pending migrations or unavailable): %s", exc)
        
    yield
    # Shutdown: dispose engine
    await engine.dispose()

app = FastAPI(
    title="Issue Tracker",
    description="Prosty i nowoczesny system śledzenia zgłoszeń",
    version="1.0.0",
    lifespan=lifespan
)

# Setup Jinja2 templates
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))
templates.env.filters["safe_markdown"] = render_markdown
app.state.templates = templates

# Mount static assets
static_dir = BASE_DIR / "static"
static_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# Mount routers
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(issues.router)
app.include_router(comments.router)
app.include_router(admin_users.router)
app.include_router(admin_types.router)
app.include_router(admin_projects.router)
app.include_router(attachments.router)

# Custom exception handler for 401 / unauthorized to redirect to login
@app.exception_handler(status.HTTP_401_UNAUTHORIZED)
async def unauthorized_handler(request: Request, exc):
    if request.headers.get("HX-Request") or "application/json" in request.headers.get("accept", ""):
        return HTMLResponse("<div class='alert alert-danger'>Sesja wygasła. Odśwież stronę i zaloguj się ponownie.</div>", status_code=401)
    return RedirectResponse(url=f"/login?next={request.url.path}", status_code=status.HTTP_302_FOUND)


ERROR_TITLES = {
    400: "Nieprawidłowe żądanie",
    403: "Brak dostępu",
    404: "Nie znaleziono",
    405: "Niedozwolona metoda",
    413: "Plik jest za duży",
    500: "Wystąpił błąd serwera",
}


def _wants_html(request: Request) -> bool:
    """Full-page browser navigation (not HTMX, not an API client)."""
    if request.headers.get("HX-Request"):
        return False
    accept = request.headers.get("accept", "")
    return "text/html" in accept and "application/json" not in accept


def _render_error(request: Request, status_code: int, detail: str | None) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="error.html",
        context={
            "current_user": None,
            "csrf_token": "",
            "status_code": status_code,
            "title": ERROR_TITLES.get(status_code, "Błąd"),
            "detail": detail,
        },
        status_code=status_code,
    )


@app.exception_handler(StarletteHTTPException)
async def html_error_handler(request: Request, exc: StarletteHTTPException):
    # Redirects (e.g. to /login) and 401 keep their behaviour; browsers get a page instead of raw JSON
    if exc.status_code == status.HTTP_401_UNAUTHORIZED:
        return await unauthorized_handler(request, exc)
    if exc.status_code >= 400 and _wants_html(request):
        detail = exc.detail if isinstance(exc.detail, str) else None
        return _render_error(request, exc.status_code, detail)
    return await http_exception_handler(request, exc)


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    import logging
    logging.getLogger("uvicorn.error").exception("Unhandled error on %s %s", request.method, request.url.path)
    if _wants_html(request):
        return _render_error(request, 500, None)
    return HTMLResponse("Wystąpił błąd serwera.", status_code=500)
