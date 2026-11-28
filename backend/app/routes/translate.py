"""POST /translate: a question or entry exercise in another language (BUILD_PLAN 1.5).

Prepared languages are answered from content.json. Anything else goes to the `Translator`
service (today: 503; BUILD_PLAN A6 plugs in the cached Bedrock translator).
Errors: 400 bad request / lang code, 404 unknown id, 422 / 429 / 503 from the translator.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from app.content_store import ContentStore, get_content_store
from app.translator import (
    Translation,
    TranslationError,
    TranslationStatus,
    Translator,
    get_translator,
    prepared_translation,
)

# language, optional script, optional region: de, pt-BR, sr-Latn, zh-Hant-TW, es-419. Nothing else:
# every accepted tag is cached and translated by its base language anyway (app.live_translator).
# Mirrored in frontend/src/api/translate.ts (LANG_RE).
LANG_PATTERN = r"^[a-z]{2,3}(-[A-Z][a-z]{3})?(-(?:[A-Z]{2}|[0-9]{3}))?$"

router = APIRouter()


class TranslateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str = Field(min_length=1, max_length=100, description="Question or entry id.")
    lang: str = Field(pattern=LANG_PATTERN, max_length=35, description="BCP-47 language code.")


class KeyTermOut(BaseModel):
    id: str
    text: str


class TranslateResponse(BaseModel):
    question_id: str
    lang: str
    text: str
    key_terms: list[KeyTermOut]
    translation_status: TranslationStatus
    cached: bool


@router.post("/translate")
def translate(
    body: TranslateRequest,
    request: Request,
    store: Annotated[ContentStore, Depends(get_content_store)],
    translator: Annotated[Translator, Depends(get_translator)],
) -> TranslateResponse:
    item = store.text_item(body.question_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Unknown question_id.")

    result = prepared_translation(item, body.lang)
    if result is None:
        try:
            result = translator.translate(item, body.lang)
        except TranslationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    request.state.cached = result.cached  # picked up by the request log line
    return _response(item.id, result)


def _response(question_id: str, result: Translation) -> TranslateResponse:
    return TranslateResponse(
        question_id=question_id,
        lang=result.lang,
        text=result.text,
        key_terms=[KeyTermOut(id=t.id, text=t.text) for t in result.key_terms],
        translation_status=result.translation_status,
        cached=result.cached,
    )
