import json
from pathlib import Path
from typing import Any

import pytest

from app.config import BACKEND_DIR
from app.content_store import ContentNotFoundError, ContentStore
from pipeline.validate import validate_content

REAL_CONTENT = BACKEND_DIR.parent / "content" / "content.json"


def test_fixture_follows_the_data_contract(app_content: dict[str, Any]) -> None:
    assert validate_content(app_content) == []


def test_indexes_by_id(app_content: dict[str, Any]) -> None:
    store = ContentStore(app_content)
    assert store.version == "1.0"
    assert set(store.concepts) == {"frac_equiv", "frac_add"}
    assert set(store.questions) == {"frac_equiv_1", "frac_add_1"}
    assert set(store.entries) == {"entry_garden"}


def test_text_item_for_question_and_entry(app_content: dict[str, Any]) -> None:
    store = ContentStore(app_content)
    question = store.text_item("frac_add_1")
    assert question is not None
    assert question.kind == "question"
    assert question.concept == "frac_add"
    assert [t.id for t in question.key_terms] == ["denominator"]

    entry = store.text_item("entry_garden")
    assert entry is not None
    assert entry.kind == "entry"
    assert entry.translation_status["de"] == "human"


def test_optional_fields_default_to_empty(app_content: dict[str, Any]) -> None:
    question = ContentStore(app_content).text_item("frac_equiv_1")
    assert question is not None
    assert question.key_terms == ()


def test_unknown_id(app_content: dict[str, Any]) -> None:
    assert ContentStore(app_content).text_item("nope") is None


def test_missing_file_is_a_clear_error(tmp_path: Path) -> None:
    missing = tmp_path / "content.json"
    with pytest.raises(ContentNotFoundError, match="CONTENT_PATH") as exc:
        ContentStore.from_path(missing)
    assert str(missing) in str(exc.value)


def test_broken_file_is_a_clear_error(tmp_path: Path) -> None:
    broken = tmp_path / "content.json"
    broken.write_text('{"version": "1.0"', encoding="utf-8")
    with pytest.raises(ContentNotFoundError, match="not valid content JSON"):
        ContentStore.from_path(broken)


def test_from_path_round_trip(tmp_path: Path, app_content: dict[str, Any]) -> None:
    path = tmp_path / "content.json"
    path.write_text(json.dumps(app_content, ensure_ascii=False), encoding="utf-8")
    assert ContentStore.from_path(path).text_item("frac_add_1") is not None


@pytest.mark.skipif(not REAL_CONTENT.is_file(), reason="content/content.json not present")
def test_real_content_loads_and_every_item_resolves() -> None:
    store = ContentStore.from_path(REAL_CONTENT)
    for item_id in [*store.questions, *store.entries]:
        item = store.text_item(item_id)
        assert item is not None
        assert item.text
