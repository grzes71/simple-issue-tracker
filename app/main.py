from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request, status
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse, HTMLResponse
from app.core.config import settings
from app.core.database import engine, Base, AsyncSessionLocal
from app.core.init_db import init_db
from app.core.markdown import render_markdown
from app.routers import auth, issues, comments, admin_users, admin_types, health, attachments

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
app.include_router(attachments.router)

# Custom exception handler for 401 / unauthorized to redirect to login
@app.exception_handler(status.HTTP_401_UNAUTHORIZED)
async def unauthorized_handler(request: Request, exc):
    if request.headers.get("HX-Request") or "application/json" in request.headers.get("accept", ""):
        return HTMLResponse("<div class='alert alert-danger'>Sesja wygasła. Odśwież stronę i zaloguj się ponownie.</div>", status_code=401)
    return RedirectResponse(url=f"/login?next={request.url.path}", status_code=status.HTTP_302_FOUND)
