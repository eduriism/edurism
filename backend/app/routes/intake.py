"""POST /intake: place the learner's problem in the concept graph (one AI step, before a diagnosis).

Request: {"text", "answer"?, "level"?}. Response 200:
  {"status": "ok" | "not_covered" | "not_math" | "too_vague", "concept_id", "area_id", "level",
   "confidence", "suspects": [...], "alternatives": [...]}
`not_covered` = the problem belongs to a concept that has no exercises yet (concept_id is set,
alternatives may hold covered neighbours). Errors: 400 bad request, 429 throttled, 503 intake
unavailable (no Bedrock configured, or INTAKE_ENABLED=false): the app then offers the map.
The text is never logged.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.intake import Intake, IntakeError, get_intake

router = APIRouter()


class IntakeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=3, max_length=2000, description="Problem or description.")
    answer: str | None = Field(default=None, max_length=200, description="Learner's answer.")
    level: Literal["school", "high_school", "university"] | None = None


class IntakeResponse(BaseModel):
    status: Literal["ok", "not_covered", "not_math", "too_vague"]
    concept_id: str | None
    area_id: str | None
    level: str | None
    confidence: Literal["high", "medium", "low"]
    suspects: list[str]
    alternatives: list[str]


@router.post("/intake")
def intake(body: IntakeRequest, service: Annotated[Intake, Depends(get_intake)]) -> IntakeResponse:
    if not body.text.strip():
        raise HTTPException(status_code=400, detail="Empty text.")
    try:
        p = service.place(body.text, body.answer, body.level)
    except IntakeError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return IntakeResponse(
        status=p.status,
        concept_id=p.concept_id,
        area_id=p.area_id,
        level=p.level,
        confidence=p.confidence,  # type: ignore[arg-type]
        suspects=list(p.suspects),
        alternatives=list(p.alternatives),
    )
