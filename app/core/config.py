from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "AutoPilot ML"
    app_env: str = "development"
    secret_key: str = Field(min_length=16)
    database_url: str
    max_upload_size_mb: int = 100
    data_storage_dir: Path = BASE_DIR.parent / "AutoPilotMLData"
    max_archive_files: int = 2_000
    max_archive_size_mb: int = 500

    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")


settings = Settings()
