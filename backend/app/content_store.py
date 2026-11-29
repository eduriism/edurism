"""Read-only access to content/content.json (docs/DECISIONS.md, "Data contract").

The file is loaded and indexed once per process, on first use. Tests inject their own store
through FastAPI's dependency overrides (see `get_content_store`).

The store trusts the file's shape: content is validated by `pipeline.validate` before it is
committed or packaged. It never imports the pipeline (jsonschema/sympy are not in the Lambda).
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import Depends

from app.config import Settings, get_settings

LocalizedText = Mapping[str, str]


class ContentNotFoundError(RuntimeError):
    """The content file is missing or unreadable."""


@dataclass(frozen=True)
class KeyTerm:
    id: str
    text: LocalizedText


@dataclass(frozen=True)
class TextItem:
    """Something a learner reads and that can be translated: a question or an entry exercise."""

    id: str
    kind: Literal["question", "entry"]
    concept: str
    text: LocalizedText
    key_terms: tuple[KeyTerm, ...]
    translation_status: Mapping[str, str]
    # The item's correct answer when content has one (questions always; entries optionally).
    # Used by the live translator to reject translations that give the answer away.
    answer: str | None = None


#: v3: an entry exercise is a bank question shown as the starting exercise; its id is this
#: prefix + the question id (frontend/src/content/session.ts, `entryIdFor`).
ENTRY_PREFIX = "entry__"


class ContentStore:
    def __init__(self, content: Mapping[str, Any], bank: Iterable[Mapping[str, Any]] = ()) -> None:
        self.version: str = content["version"]
        self.concepts: dict[str, dict[str, Any]] = {c["id"]: c for c in content["concepts"]}
        self.questions: dict[str, dict[str, Any]] = {q["id"]: q for q in content["questions"]}
        self.entries: dict[str, dict[str, Any]] = {e["id"]: e for e in content["entries"]}
        self._items: dict[str, TextItem] = {}
        for kind, by_id in [("question", self.questions), ("entry", self.entries)]:
            for item_id, item in by_id.items():
                self._items[item_id] = _text_item(kind, item)
        # v3 question bank (content/bank/*.json): questions by id; v2 ids win on a clash.
        for q in bank:
            self._items.setdefault(q["id"], _text_item("question", q))

    @classmethod
    def from_path(cls, path: Path) -> ContentStore:
        try:
            raw = path.read_text(encoding="utf-8")
        except FileNotFoundError as exc:
            raise ContentNotFoundError(
                f"Content file not found: {path}. Set CONTENT_PATH, or run the app from a "
                "checkout that has content/content.json."
            ) from exc
        try:
            return cls(json.loads(raw), load_bank(path.parent / "bank"))
        except (json.JSONDecodeError, KeyError, TypeError) as exc:
            raise ContentNotFoundError(f"Content file is not valid content JSON: {path}") from exc

    def text_item(self, item_id: str) -> TextItem | None:
        """A question or an entry by id (ids are unique across both), or None.

        `entry__<question id>` is a v3 starting exercise: the bank question, as an entry.
        """
        item = self._items.get(item_id)
        if item is None and item_id.startswith(ENTRY_PREFIX):
            q = self._items.get(item_id[len(ENTRY_PREFIX) :])
            if q is not None and q.kind == "question":
                return replace(q, id=item_id, kind="entry")
        return item


def load_bank(bank_dir: Path) -> list[dict[str, Any]]:
    """Every question of content/bank/*.json (empty when there is no bank)."""
    if not bank_dir.is_dir():
        return []
    out: list[dict[str, Any]] = []
    for path in sorted(bank_dir.glob("*.json")):
        out.extend(json.loads(path.read_text(encoding="utf-8")).get("questions", []))
    return out


def _text_item(kind: Literal["question", "entry"], item: Mapping[str, Any]) -> TextItem:
    return TextItem(
        id=item["id"],
        kind=kind,
        concept=item["concept"],
        text=item["text"],
        key_terms=tuple(KeyTerm(id=t["id"], text=t["text"]) for t in item.get("key_terms", [])),
        translation_status=item.get("translation_status", {}),
        answer=item.get("answer"),
    )


@lru_cache
def _load(path: Path) -> ContentStore:
    return ContentStore.from_path(path)


def get_content_store(settings: Annotated[Settings, Depends(get_settings)]) -> ContentStore:
    """FastAPI dependency: the process-wide store for the configured content path."""
    return _load(settings.resolved_content_path)
