"""On-demand translation service used by POST /translate for languages that aren't prepared.

The route depends on the `Translator` protocol, not on an implementation:
- `CachedBedrockTranslator` (app/live_translator.py, BUILD_PLAN A6: DynamoDB cache + Bedrock
  structured output + validation) when TRANSLATIONS_TABLE and BEDROCK_MODEL_ID are both set;
- `UnavailableTranslator` (always 503) otherwise, e.g. locally without AWS, or when
  TRANSLATE_ENABLED=false (the cost switch in docs/DEPLOY.md).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Literal, Protocol

from fastapi import Depends

from app.config import Settings, get_settings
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


class UnsupportedLanguage(TranslationError):
    """The language is not one the app offers (app/languages.py)."""

    status_code = 400


def prepared_translation(item: TextItem, lang: str) -> Translation | None:
    """The translation already in content, or None if `lang` isn't prepared for this item.

    - Exact language match first; a regional tag (`de-AT`) falls back to its base language
      (`de`) for the lookup. `Translation.lang` echoes the requested tag (the frontend checks
      that the response is for the language it asked for), as the live translator does.
    - A key term without text in that language is left out rather than shown in another
      language (`pipeline.validate` rejects such content, so this only guards bad files).
    - A missing `translation_status` counts as `machine`: never claim a review that isn't recorded.
    """
    served = lang if lang in item.text else lang.split("-", 1)[0]
    if served not in item.text:
        return None
    status = item.translation_status.get(served, "machine")
    return Translation(
        lang=lang,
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
    """Used when on-demand translation is not configured (no table or no model id)."""

    def translate(self, item: TextItem, lang: str) -> Translation:
        raise TranslationUnavailable("On-demand translation is not available yet.")


@lru_cache(maxsize=4)
def _live_translator(table: str, model_id: str, region: str) -> Translator:
    # Imported here: app.live_translator imports this module, and a process without the live
    # configuration never needs it. One instance per process keeps its AWS clients warm.
    from app.live_translator import CachedBedrockTranslator

    return CachedBedrockTranslator(table=table, model_id=model_id, region=region)


def get_translator(settings: Annotated[Settings, Depends(get_settings)]) -> Translator:
    """FastAPI dependency. Override in tests via `app.dependency_overrides`.

    No AWS client is created here: they are made lazily on the first cache lookup / model call,
    so requests for prepared languages never pay for them.
    """
    if not settings.translate_enabled:
        return UnavailableTranslator()
    if settings.translations_table and settings.bedrock_model_id:
        return _live_translator(
            settings.translations_table, settings.bedrock_model_id, settings.aws_region
        )
    if settings.bedrock_model_id and settings.local_translation_cache:
        return _memory_translator(settings.bedrock_model_id, settings.aws_region)
    return UnavailableTranslator()


@lru_cache(maxsize=4)
def _memory_translator(model_id: str, region: str) -> Translator:
    from app.live_translator import MemoryCachedBedrockTranslator

    return MemoryCachedBedrockTranslator(model_id=model_id, region=region)
