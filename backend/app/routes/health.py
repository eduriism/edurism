"""GET /health: liveness check for the API Gateway / Lambda and for local dev."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.config import Settings, get_settings

router = APIRouter()


class HealthResponse(BaseModel):
    status: Literal["ok"]
    version: str


@router.get("/health")
def health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    # Deliberately doesn't load content: health stays cheap and independent of the data file.
    return HealthResponse(status="ok", version=settings.git_sha)
