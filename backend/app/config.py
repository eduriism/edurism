"""Runtime settings, read from environment variables (and `backend/.env` locally)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# The directory that contains `app/` (i.e. `backend/`). Relative paths resolve against it,
# so the app behaves the same whatever the working directory is (uvicorn, pytest, Lambda).
BACKEND_DIR = Path(__file__).resolve().parent.parent

# Packaged content (copied in by infra/build.sh for Lambda) wins over the repo copy.
PACKAGED_CONTENT = Path("app/_content/content.json")
REPO_CONTENT = Path("../content/content.json")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    aws_region: str = "eu-west-1"
    bedrock_model_id: str = ""
    translations_table: str = ""
    # Comma-separated list of origins allowed by CORS.
    allowed_origins: str = "http://localhost:5173"
    # Empty = auto: packaged content if present, else the repo's content/content.json.
    content_path: str = ""
    # Reported by GET /health; the deploy sets it to the commit SHA.
    git_sha: str = "dev"
    # "false" switches on-demand (Bedrock) translation off: unprepared languages answer 503,
    # prepared languages and /health keep working (docs/DEPLOY.md, "Translation off").
    translate_enabled: bool = True

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def resolved_content_path(self) -> Path:
        if self.content_path:
            return _resolve(Path(self.content_path))
        packaged = _resolve(PACKAGED_CONTENT)
        return packaged if packaged.is_file() else _resolve(REPO_CONTENT)


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else (BACKEND_DIR / path).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
