"""On-demand translation service used by POST /translate for languages that aren't prepared.

The route depends on the `Translator` protocol, not on an implementation. Today the only
implementation is `UnavailableTranslator` (always 503). The live version (BUILD_PLAN A6:
DynamoDB cache + Bedrock structured output + validation) implements the same protocol and
replaces `get_translator`; the route doesn't change.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

from app.content_store import TextItem

TranslationStatus = Literal["human", "reviewed", "machine"]


@dataclass(frozen=True)
class TranslatedTerm:
    id: str
    text: str


@dataclass(frozen=True)
class Translation:
    lang: str
    text: str
    key_terms: tuple[TranslatedTerm, ...]
    translation_status: TranslationStatus
    cached: bool


class TranslationError(Exception):
    """Base class. `status_code` is the HTTP status the route answers with (BUILD_PLAN 1.5)."""

    status_code = 503


class TranslationRejected(TranslationError):
    """The model's output failed validation (numbers, key terms, leaked answer)."""

    status_code = 422


class TranslationThrottled(TranslationError):
    status_code = 429


class TranslationUnavailable(TranslationError):
    status_code = 503


def prepared_translation(item: TextItem, lang: str) -> Translation | None:
    """The translation already in content, or None if `lang` isn't prepared for this item.

    - Exact language match first; a regional tag (`de-AT`) falls back to its base language
      (`de`). `Translation.lang` is the language actually served.
    - A key term without text in that language is left out rather than shown in another
      language (`pipeline.validate` rejects such content, so this only guards bad files).
    - A missing `translation_status` counts as `machine`: never claim a review that isn't recorded.
    """
    served = lang if lang in item.text else lang.split("-", 1)[0]
    if served not in item.text:
        return None
    status = item.translation_status.get(served, "machine")
    return Translation(
        lang=served,
        text=item.text[served],
        key_terms=tuple(
            TranslatedTerm(id=term.id, text=term.text[served])
            for term in item.key_terms
            if served in term.text
        ),
        translation_status=status if status in ("human", "reviewed") else "machine",
        cached=True,
    )


class Translator(Protocol):
    def translate(self, item: TextItem, lang: str) -> Translation:
        """Translate `item` into `lang` or raise a `TranslationError`."""
        ...


class UnavailableTranslator:
    """Placeholder until on-demand translation is wired up (BUILD_PLAN A6)."""

    def translate(self, item: TextItem, lang: str) -> Translation:
        raise TranslationUnavailable("On-demand translation is not available yet.")


def get_translator() -> Translator:
    """FastAPI dependency. Override in tests via `app.dependency_overrides`."""
    return UnavailableTranslator()
