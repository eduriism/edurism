"""Shared fixtures for the API tests (test_app_*.py). Other suites don't need any of these."""

from __future__ import annotations

import json
import logging
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.config import Settings
from app.content_store import ContentStore, get_content_store
from app.main import create_app

FIXTURES = Path(__file__).parent / "fixtures"
ALLOWED_ORIGINS = "http://localhost:5173, https://main.example.amplifyapp.com"


@pytest.fixture
def app_content() -> dict[str, Any]:
    """A small content file that follows the DECISIONS.md data contract exactly."""
    return json.loads((FIXTURES / "app_content.json").read_text(encoding="utf-8"))


@pytest.fixture
def test_settings() -> Settings:
    # _env_file=None: a developer's backend/.env must not change test results. The AI settings
    # are pinned empty too, so TRANSLATIONS_TABLE / BEDROCK_MODEL_ID exported in a shell can't
    # switch the API tests onto the live (AWS) translator.
    return Settings(
        _env_file=None,
        allowed_origins=ALLOWED_ORIGINS,
        git_sha="test-sha",
        translations_table="",
        bedrock_model_id="",
        translate_enabled=True,
    )


@pytest.fixture
def app(test_settings: Settings, app_content: dict[str, Any]) -> FastAPI:
    application = create_app(test_settings)
    store = ContentStore(app_content)
    application.dependency_overrides[get_content_store] = lambda: store
    return application


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c


@pytest.fixture
def request_log() -> Iterator[list[dict[str, Any]]]:
    """The structured request log lines emitted during the test, parsed."""
    lines: list[dict[str, Any]] = []

    class Collect(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            lines.append(json.loads(record.getMessage()))

    handler = Collect()
    logger = logging.getLogger("edurism.request")
    logger.addHandler(handler)
    yield lines
    logger.removeHandler(handler)
