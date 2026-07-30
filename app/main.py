from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import BASE_DIR, settings
from app.db.session import Base, SessionLocal, engine
from app.models import Dataset, Project, User  # Registers model metadata.
from app.routers import auth, projects
from app.services.auth import current_user


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(title=settings.app_name, lifespan=lifespan)
app.add_middleware(SessionMiddleware, secret_key=settings.secret_key, https_only=settings.app_env == "production")
app.mount("/static", StaticFiles(directory=BASE_DIR / "app" / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "app" / "templates")
app.include_router(auth.router)
app.include_router(projects.router)


@app.get("/")
def home(request: Request):
    return templates.TemplateResponse(request, "index.html", {"auth_error": request.query_params.get("auth_error")})


@app.get("/dashboard")
def dashboard(request: Request):
    with SessionLocal() as db:
        user = current_user(request, db)
        if not user:
            return RedirectResponse("/", status_code=303)
        projects_list = db.scalars(
            select(Project).where(Project.owner_id == user.id).options(selectinload(Project.datasets)).order_by(Project.created_at.desc())
        ).all()
        return templates.TemplateResponse(request, "dashboard.html", {
            "user": user, "projects": projects_list, "project_error": request.query_params.get("project_error"),
            "upload_error": request.query_params.get("upload_error"), "uploaded": request.query_params.get("uploaded"),
            "project_deleted": request.query_params.get("project_deleted"),
        })


@app.get("/health")
def health():
    return {"status": "ok", "service": settings.app_name}
