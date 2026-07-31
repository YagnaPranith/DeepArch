from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Form, Request, UploadFile, File, status
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import BASE_DIR
from app.db.session import get_db
from app.models.dataset import Dataset
from app.models.project import Project
from app.models.project_prompt import ProjectPrompt
from app.models.user import User
from app.services.auth import current_user
from app.services.analyzer import analyze_dataset
from app.services.storage import delete_upload, remove_empty_project_folder, save_upload

router = APIRouter()
templates = Jinja2Templates(directory=BASE_DIR / "app" / "templates")


def require_user(request: Request, db: Session) -> User | RedirectResponse:
    user = current_user(request, db)
    return user or RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/projects")
def create_project(request: Request, name: str = Form(), description: str = Form(""), db: Session = Depends(get_db)):
    user = require_user(request, db)
    if isinstance(user, RedirectResponse):
        return user
    if not name.strip():
        return RedirectResponse("/dashboard?project_error=Project name is required.", status_code=303)
    project = Project(name=name.strip(), description=description.strip() or None, owner_id=user.id)
    db.add(project)
    db.commit()
    return RedirectResponse("/dashboard", status_code=303)


@router.post("/projects/{project_id}/datasets")
async def upload_dataset(project_id: int, request: Request, dataset: UploadFile = File(), db: Session = Depends(get_db)):
    user = require_user(request, db)
    if isinstance(user, RedirectResponse):
        return user
    project = db.scalar(select(Project).where(Project.id == project_id, Project.owner_id == user.id))
    if not project:
        return RedirectResponse("/dashboard?upload_error=Project not found.", status_code=303)
    try:
        stored_path, file_type, size_bytes = await save_upload(dataset, user.name, user.id, project.id)
    except Exception as exc:
        message = str(exc.detail) if hasattr(exc, "detail") else "Unable to upload file."
        return RedirectResponse(f"/projects/{project.id}?{urlencode({'upload_error': message})}", status_code=303)
    saved_dataset = Dataset(original_name=dataset.filename or "dataset", stored_path=stored_path, file_type=file_type, size_bytes=size_bytes, project_id=project.id)
    db.add(saved_dataset)
    db.commit()
    db.refresh(saved_dataset)
    prompt_record = db.scalar(select(ProjectPrompt).where(ProjectPrompt.project_id == project.id))
    try:
        analyze_dataset(db, saved_dataset, prompt_record.content if prompt_record else "")
    except Exception:
        return RedirectResponse(f"/projects/{project.id}?uploaded=1&analysis_error=1", status_code=303)
    return RedirectResponse(f"/projects/{project.id}?uploaded=1&analyzed=1", status_code=303)


@router.get("/projects/{project_id}")
def project_detail(project_id: int, request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if isinstance(user, RedirectResponse):
        return user
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == user.id).options(selectinload(Project.datasets).selectinload(Dataset.analysis))
    )
    if not project:
        return RedirectResponse("/dashboard", status_code=303)
    prompt = db.scalar(select(ProjectPrompt).where(ProjectPrompt.project_id == project.id))
    return templates.TemplateResponse(request, "project_detail.html", {
        "user": user,
        "project": project,
        "prompt": prompt.content if prompt else "",
        "uploaded": request.query_params.get("uploaded"),
        "analyzed": request.query_params.get("analyzed"),
        "analysis_error": request.query_params.get("analysis_error"),
        "upload_error": request.query_params.get("upload_error"),
        "dataset_deleted": request.query_params.get("dataset_deleted"),
        "prompt_saved": request.query_params.get("prompt_saved"),
    })


@router.post("/projects/{project_id}/prompt")
def save_project_prompt(project_id: int, request: Request, prompt: str = Form(""), db: Session = Depends(get_db)):
    user = require_user(request, db)
    if isinstance(user, RedirectResponse):
        return user
    project = db.scalar(select(Project).where(Project.id == project_id, Project.owner_id == user.id))
    if not project:
        return RedirectResponse("/dashboard", status_code=303)
    existing = db.scalar(select(ProjectPrompt).where(ProjectPrompt.project_id == project.id))
    if existing:
        existing.content = prompt.strip()
    else:
        db.add(ProjectPrompt(project_id=project.id, content=prompt.strip()))
    db.commit()
    return RedirectResponse(f"/projects/{project.id}?prompt_saved=1", status_code=303)


@router.post("/datasets/{dataset_id}/analyze")
def refresh_analysis(dataset_id: int, request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if isinstance(user, RedirectResponse):
        return user
    dataset = db.scalar(select(Dataset).join(Project).where(Dataset.id == dataset_id, Project.owner_id == user.id))
    if not dataset:
        return RedirectResponse("/dashboard", status_code=303)
    prompt_record = db.scalar(select(ProjectPrompt).where(ProjectPrompt.project_id == dataset.project_id))
    try:
        analyze_dataset(db, dataset, prompt_record.content if prompt_record else "")
    except Exception:
        return RedirectResponse(f"/projects/{dataset.project_id}?analysis_error=1", status_code=303)
    return RedirectResponse(f"/projects/{dataset.project_id}?analyzed=1", status_code=303)


@router.post("/datasets/{dataset_id}/delete")
def delete_dataset(dataset_id: int, request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if isinstance(user, RedirectResponse):
        return user
    dataset = db.scalar(
        select(Dataset).join(Project).where(Dataset.id == dataset_id, Project.owner_id == user.id)
    )
    if not dataset:
        return RedirectResponse("/dashboard", status_code=303)
    project_id = dataset.project_id
    try:
        delete_upload(dataset.stored_path)
    except Exception as exc:
        message = str(exc.detail) if hasattr(exc, "detail") else "Unable to remove the dataset file."
        return RedirectResponse(f"/projects/{project_id}?{urlencode({'upload_error': message})}", status_code=303)
    db.delete(dataset)
    db.commit()
    return RedirectResponse(f"/projects/{project_id}?dataset_deleted=1", status_code=303)


@router.post("/projects/{project_id}/delete")
def delete_project(project_id: int, request: Request, db: Session = Depends(get_db)):
    user = require_user(request, db)
    if isinstance(user, RedirectResponse):
        return user
    project = db.scalar(
        select(Project).where(Project.id == project_id, Project.owner_id == user.id).options(selectinload(Project.datasets))
    )
    if not project:
        return RedirectResponse("/dashboard", status_code=303)
    try:
        for dataset in project.datasets:
            delete_upload(dataset.stored_path)
    except Exception as exc:
        message = str(exc.detail) if hasattr(exc, "detail") else "Unable to remove every dataset file."
        return RedirectResponse(f"/projects/{project_id}?{urlencode({'upload_error': message})}", status_code=303)
    db.query(ProjectPrompt).filter(ProjectPrompt.project_id == project.id).delete()
    db.delete(project)
    db.commit()
    remove_empty_project_folder(user.name, user.id, project_id)
    return RedirectResponse("/dashboard?project_deleted=1", status_code=303)
