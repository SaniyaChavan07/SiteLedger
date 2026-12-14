
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "Shree Jay Ganesh Enterprises API"
    app_env: str = "development"

    database_url: str
    test_database_url: str = ""

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:5173"]
    )

    # JWT — must be set in .env; no insecure fallback
    jwt_secret_key: str
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30

    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
