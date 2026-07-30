from pathlib import Path
import re

from fastapi import HTTPException, UploadFile, status

from app.core.config import BASE_DIR, settings

ALLOWED_EXTENSIONS = {".csv", ".xlsx", ".xls", ".txt", ".json", ".zip"}
UPLOAD_ROOT = settings.data_storage_dir


def user_storage_folder(user_name: str, user_id: int) -> Path:
    """Return a readable, unique directory for one user's uploads."""
    safe_name = re.sub(r"[^a-zA-Z0-9]+", "-", user_name.strip()).strip("-").lower() or "user"
    return UPLOAD_ROOT / f"{safe_name}-{user_id}"


async def save_upload(file: UploadFile, user_name: str, user_id: int, project_id: int) -> tuple[str, str, int]:
    original_name = Path(file.filename or "").name
    extension = Path(original_name).suffix.lower()
    if not original_name or extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Supported files: CSV, Excel, TXT, JSON, ZIP.")

    content = await file.read()
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=f"File limit is {settings.max_upload_size_mb} MB.")

    destination_folder = user_storage_folder(user_name, user_id) / f"project-{project_id}"
    destination_folder.mkdir(parents=True, exist_ok=True)
    destination = destination_folder / original_name
    if destination.exists():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A dataset with this name already exists in this project. Rename the file and upload it again.",
        )
    destination.write_bytes(content)
    return str(destination), extension.lstrip("."), len(content)


def delete_upload(stored_path: str) -> None:
    """Delete only a file that resolves inside the managed uploads directory."""
    upload_root = UPLOAD_ROOT.resolve()
    stored_file = Path(stored_path)
    destination = (stored_file if stored_file.is_absolute() else BASE_DIR / stored_file).resolve()
    if upload_root not in destination.parents or not destination.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Stored dataset file was not found.")
    destination.unlink()


def remove_empty_project_folder(user_name: str, user_id: int, project_id: int) -> None:
    """Remove the project's directory only after all of its managed files are gone."""
    project_folder = (user_storage_folder(user_name, user_id) / f"project-{project_id}").resolve()
    upload_root = UPLOAD_ROOT.resolve()
    if upload_root not in project_folder.parents or not project_folder.exists():
        return
    try:
        project_folder.rmdir()
    except OSError:
        # Preserve the folder if it contains a file the application does not manage.
        return
