"""Runtime settings, read from environment variables (and `backend/.env` locally)."""

from __future__ import annotations

import logging
import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# The directory that contains `app/` (i.e. `backend/`). Relative paths resolve against it,
# so the app behaves the same whatever the working directory is (uvicorn, pytest, Lambda).
BACKEND_DIR = Path(__file__).resolve().parent.parent

# Packaged content (copied in by infra/build.sh for Lambda) is used on Lambda; everywhere else
# the repo copy, so a stale copy left behind by a local build.sh never shadows content edits.
PACKAGED_CONTENT = Path("app/_content/content.json")
REPO_CONTENT = Path("../content/content.json")

log = logging.getLogger("edurism.config")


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
    # Empty = auto: on Lambda (AWS_LAMBDA_FUNCTION_NAME set) the packaged copy, otherwise the
    # repo's content/content.json. The deploy sets CONTENT_PATH explicitly anyway.
    content_path: str = ""
    # Reported by GET /health; the deploy sets it to the commit SHA.
    git_sha: str = "dev"
    # Empty = graph.json next to the resolved content file (contract v3: content/graph.json).
    graph_path: str = ""
    # Local development: with BEDROCK_MODEL_ID but no TRANSLATIONS_TABLE, cache on-demand
    # translations in memory instead of answering 503. Never set on Lambda (the table is).
    local_translation_cache: bool = False
    # "false" switches POST /intake off (503); the app then offers the manual concept picker.
    intake_enabled: bool = True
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
        packaged, repo = _resolve(PACKAGED_CONTENT), _resolve(REPO_CONTENT)
        if os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
            return packaged if packaged.is_file() else repo
        if packaged.is_file() and repo.is_file() and packaged.read_bytes() != repo.read_bytes():
            log.warning(
                "%s differs from %s (a stale infra/build.sh copy); using %s",
                PACKAGED_CONTENT,
                REPO_CONTENT,
                REPO_CONTENT,
            )
        return repo if repo.is_file() else packaged

    @property
    def resolved_graph_path(self) -> Path:
        if self.graph_path:
            return _resolve(Path(self.graph_path))
        return self.resolved_content_path.parent / "graph.json"


def _resolve(path: Path) -> Path:
    return path if path.is_absolute() else (BACKEND_DIR / path).resolve()


@lru_cache
def get_settings() -> Settings:
    return Settings()
