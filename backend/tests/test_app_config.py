from pathlib import Path

import pytest

from app import config
from app.config import BACKEND_DIR, Settings


def make(**kwargs: str) -> Settings:
    return Settings(_env_file=None, **kwargs)


def test_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in [
        "AWS_REGION",
        "BEDROCK_MODEL_ID",
        "TRANSLATIONS_TABLE",
        "ALLOWED_ORIGINS",
        "CONTENT_PATH",
        "GIT_SHA",
    ]:
        monkeypatch.delenv(var, raising=False)
    s = make()
    assert s.aws_region == "eu-west-1"
    assert s.bedrock_model_id == ""
    assert s.translations_table == ""
    assert s.cors_origins == ["http://localhost:5173"]
    assert s.git_sha == "dev"


def test_reads_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALLOWED_ORIGINS", "http://localhost:5173,https://x.amplifyapp.com")
    monkeypatch.setenv("TRANSLATIONS_TABLE", "edurism-translations")
    monkeypatch.setenv("GIT_SHA", "abc123")
    s = make()
    assert s.cors_origins == ["http://localhost:5173", "https://x.amplifyapp.com"]
    assert s.translations_table == "edurism-translations"
    assert s.git_sha == "abc123"


def test_allowed_origins_tolerates_spaces_and_empty_items() -> None:
    assert make(allowed_origins=" http://a.test , ,http://b.test,").cors_origins == [
        "http://a.test",
        "http://b.test",
    ]


def test_relative_content_path_resolves_against_backend_dir() -> None:
    assert make(content_path="app/_content/content.json").resolved_content_path == (
        BACKEND_DIR / "app" / "_content" / "content.json"
    )


def test_absolute_content_path_is_kept(tmp_path: Path) -> None:
    target = tmp_path / "content.json"
    assert make(content_path=str(target)).resolved_content_path == target


def test_default_content_path_is_the_repo_copy_off_lambda(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    monkeypatch.delenv("CONTENT_PATH", raising=False)
    monkeypatch.delenv("AWS_LAMBDA_FUNCTION_NAME", raising=False)
    packaged = tmp_path / "content.json"
    monkeypatch.setattr(config, "PACKAGED_CONTENT", packaged)
    repo = BACKEND_DIR.parent / "content" / "content.json"
    assert make().resolved_content_path == repo
    packaged.write_text("{}", encoding="utf-8")  # a stale local build.sh copy
    with caplog.at_level("WARNING", logger="edurism.config"):
        assert make().resolved_content_path == repo
    assert "differs" in caplog.text


def test_default_content_path_on_lambda_is_the_packaged_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("CONTENT_PATH", raising=False)
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "team14-edurism-api")
    packaged = tmp_path / "content.json"
    monkeypatch.setattr(config, "PACKAGED_CONTENT", packaged)
    packaged.write_text("{}", encoding="utf-8")
    assert make().resolved_content_path == packaged


def test_explicit_content_path_wins_on_lambda(monkeypatch: pytest.MonkeyPatch) -> None:
    # deploy.py sets CONTENT_PATH=app/_content/content.json on the Lambda
    monkeypatch.setenv("AWS_LAMBDA_FUNCTION_NAME", "team14-edurism-api")
    monkeypatch.setenv("CONTENT_PATH", "app/_content/content.json")
    assert make().resolved_content_path == BACKEND_DIR / "app" / "_content" / "content.json"
