"""Intake: place a learner's problem (or the area they struggle with) in the concept graph.

POST /intake calls `Intake.place` once, before a diagnosis. Two Bedrock calls:

1. **Area.** The model sees every area (id, level, title) and picks up to two, or says the text
   is not maths / too vague to place.
2. **Concept.** The model sees the concepts of those areas (id, label, official statement and
   direct prerequisites) and picks the one the problem is about, up to two alternatives, and up
   to three prerequisites that most likely failed ("suspects"), using the learner's answer
   when they gave one.

Everything the model returns is checked in code against the graph: unknown ids are dropped,
suspects must be prerequisites of the chosen concept, and "covered" (enough bank questions)
is decided here, never by the model. The model never solves or grades anything. The learner's
text is sent to Bedrock and nowhere else: it is never logged or stored.
"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Annotated, Any, Literal, Protocol

from fastapi import Depends

from app.config import Settings, get_settings
from app.graph_store import GraphStore

log = logging.getLogger("edurism.intake")
if not log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(message)s"))
    log.addHandler(_handler)
    log.setLevel(logging.INFO)

Level = Literal["school", "high_school", "university"]
MAX_SUSPECTS = 3
MAX_AREAS = 3
LEVEL_NAMES = {
    "school": "school, grades K-8",
    "high_school": "high school",
    "university": "university",
}
MAX_ALTERNATIVES = 2
STATEMENT_CHARS = 160

AREA_SYSTEM = (
    "You sort maths problems for a learning app. A learner pasted a problem they failed, or "
    "described what they struggle with, possibly in any language. Pick the curriculum area(s) "
    "whose listed skills contain it, best first; when unsure between levels, include both. "
    "A topic name alone (e.g. 'percentages', 'Pythagoras', 'long division') is enough to "
    "place: that is NOT too_vague. "
    "If the text is not about mathematics, say not_math. If it is maths but far "
    "too vague to place (e.g. 'I am bad at maths'), say too_vague. Never solve the problem."
)
AREA_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "kind": {"type": "string", "enum": ["math", "not_math", "too_vague"]},
        "area_ids": {
            "type": "array",
            "items": {"type": "string"},
            "description": "1 to 3 area ids, best first",
        },
    },
    "required": ["kind", "area_ids"],
}

CONCEPT_SYSTEM = (
    "You place maths problems on a concept map for a learning app that then tests the learner "
    "to find where their understanding broke. Given the learner's text (a problem they failed, "
    "possibly with their wrong answer, or a description of what they struggle with), pick the "
    "concept that the problem is mainly about, at the level it is usually taught (e.g. computing "
    "the area of a circle from its radius is the grade-7 skill, not a high-school proof). Unless "
    "the learner states their level, choose the lowest level at which this problem is usually "
    "taught (two dice summing to 7 is a school probability problem). When two "
    "concepts fit about equally, prefer one without the [no exercises yet] mark. Put other close "
    "concepts in alternatives. Then name up to three "
    "prerequisite concepts (from the listed prerequisites of your chosen concept) that most "
    "likely caused the difficulty: use the learner's wrong answer when there is one (e.g. "
    "2/3 + 1/4 = 3/7 suggests adding numerators and denominators). Never solve the problem."
)
CONCEPT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "concept_id": {"type": "string"},
        "alternatives": {"type": "array", "items": {"type": "string"}},
        "suspects": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
    },
    "required": ["concept_id", "alternatives", "suspects", "confidence"],
}


@dataclass(frozen=True)
class Placement:
    status: Literal["ok", "not_covered", "not_math", "too_vague"]
    concept_id: str | None = None
    area_id: str | None = None
    level: str | None = None
    confidence: str = "low"
    suspects: tuple[str, ...] = ()
    alternatives: tuple[str, ...] = ()


class IntakeError(Exception):
    """`status_code` is the HTTP status the route answers with."""

    status_code = 503


class IntakeUnavailable(IntakeError):
    status_code = 503


class IntakeThrottled(IntakeError):
    status_code = 429


class Intake(Protocol):
    def place(self, text: str, answer: str | None, level: Level | None) -> Placement: ...


class UnavailableIntake:
    def place(self, text: str, answer: str | None, level: Level | None) -> Placement:
        raise IntakeUnavailable("Intake is not available.")


# --------------------------------------------------------------------------------- logic


def _learner_block(text: str, answer: str | None, level: Level | None) -> str:
    parts = [f"Learner's text:\n<<<\n{text.strip()}\n>>>"]
    if answer and answer.strip():
        parts.append(f"Learner's answer: <<<{answer.strip()}>>>")
    if level:
        parts.append(f"The learner says their level is: {level.replace('_', ' ')}.")
    return "\n".join(parts)


def area_prompt(graph: GraphStore, text: str, answer: str | None, level: Level | None) -> str:
    # Each area with every concept label in it: the title alone is too coarse to route well
    # (e.g. "area of a circle" is in K-8 Geometry, not in high-school "Geometric measurement").
    blocks = []
    for a in graph.areas.values():
        concepts = graph.by_area.get(a["id"])
        if not concepts:
            continue
        labels = "; ".join(c["name"]["en"] for c in concepts)
        blocks.append(f"- {a['id']} ({LEVEL_NAMES[a['level']]}): {a['title']['en']}. {labels}")
    areas = "\n".join(blocks)
    learner = _learner_block(text, answer, level)
    return f"Areas (id, level, title, the skills in it):\n{areas}\n\n{learner}"


def concept_prompt(
    graph: GraphStore, area_ids: list[str], text: str, answer: str | None, level: Level | None
) -> str:
    lines: list[str] = []
    for area_id in area_ids:
        area = graph.areas[area_id]
        lines.append(f"Area {area_id}: {area['title']['en']}")
        for c in graph.by_area.get(area_id, []):
            statement = c["statement"]["en"][:STATEMENT_CHARS]
            pre = ", ".join(c["prereqs"]) or "none"
            mark = "" if graph.covered(c["id"]) else " [no exercises yet]"
            lines.append(
                f"- {c['id']}: {c['name']['en']}{mark}. {statement} [prerequisites: {pre}]"
            )
    listed = {c["id"] for a in area_ids for c in graph.by_area.get(a, [])}
    extra = sorted(
        {p for a in area_ids for c in graph.by_area.get(a, []) for p in c["prereqs"]} - listed
    )
    if extra:
        lines.append("Other prerequisite concepts:")
        lines += [f"- {p}: {graph.concepts[p]['name']['en']}" for p in extra if p in graph.concepts]
    return "\n".join(lines) + "\n\n" + _learner_block(text, answer, level)


def choose_areas(graph: GraphStore, data: dict[str, Any]) -> tuple[str, list[str]]:
    kind = data.get("kind")
    if kind not in ("math", "not_math", "too_vague"):
        kind = "math"
    ids = [a for a in data.get("area_ids") or [] if isinstance(a, str) and a in graph.areas]
    return kind, list(dict.fromkeys(ids))[:MAX_AREAS]


def placement_from(graph: GraphStore, area_ids: list[str], data: dict[str, Any]) -> Placement:
    """Check the model's concept choice against the graph (never trust the ids)."""
    allowed = {c["id"] for a in area_ids for c in graph.by_area.get(a, [])}
    cid = data.get("concept_id")
    alternatives = [
        a for a in data.get("alternatives") or [] if isinstance(a, str) and a in allowed
    ]
    if cid not in allowed:
        if not alternatives:
            return Placement(status="too_vague")
        cid, alternatives = alternatives[0], alternatives[1:]
    alternatives = [a for a in dict.fromkeys(alternatives) if a != cid][:MAX_ALTERNATIVES]
    ancestors = graph.ancestors(cid)
    suspects = [
        s
        for s in dict.fromkeys(data.get("suspects") or [])
        if isinstance(s, str) and s in ancestors and graph.covered(s)
    ][:MAX_SUSPECTS]
    confidence = data.get("confidence")
    concept = graph.concepts[cid]
    covered = graph.covered(cid)
    return Placement(
        status="ok" if covered else "not_covered",
        concept_id=cid,
        area_id=concept["area"],
        level=concept["level"],
        confidence=confidence if confidence in ("high", "medium", "low") else "low",
        suspects=tuple(suspects) if covered else (),
        alternatives=tuple(a for a in alternatives if graph.covered(a)),
    )


@dataclass
class BedrockIntake:
    """`Intake` backed by Amazon Bedrock (structured output via a forced tool)."""

    graph: GraphStore
    model_id: str
    region: str
    client: Any = None
    usage: list[dict[str, Any]] = field(default_factory=list)

    def _call(self, prompt: str, schema: dict, tool: str, system: str) -> dict[str, Any]:
        from pipeline import bedrock  # boto3-only module, shipped in the Lambda

        client = self.client or bedrock.get_client(region=self.region)
        try:
            data, usage = bedrock.converse_structured(
                prompt,
                schema,
                tool_name=tool,
                system=system,
                client=client,
                model_id=self.model_id,
                max_tokens=600,
                max_attempts=3,
                max_delay=4.0,
            )
        except bedrock.BedrockError as exc:
            if exc.code in ("ThrottlingException", "TooManyRequestsException"):
                raise IntakeThrottled("Too many requests.") from exc
            raise IntakeUnavailable("Intake failed.") from exc
        self.usage.append(
            {"tool": tool, "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens}
        )
        return data

    def place(self, text: str, answer: str | None, level: Level | None) -> Placement:
        started = time.perf_counter()
        data = self._call(
            area_prompt(self.graph, text, answer, level), AREA_SCHEMA, "choose_area", AREA_SYSTEM
        )
        kind, area_ids = choose_areas(self.graph, data)
        if kind != "math" or not area_ids:
            result = Placement(status="not_math" if kind == "not_math" else "too_vague")
        else:
            data = self._call(
                concept_prompt(self.graph, area_ids, text, answer, level),
                CONCEPT_SCHEMA,
                "choose_concept",
                CONCEPT_SYSTEM,
            )
            result = placement_from(self.graph, area_ids, data)
        # Never the learner's text: outcome, ids and cost only.
        log.info(
            json.dumps(
                {
                    "event": "intake",
                    "status": result.status,
                    "concept_id": result.concept_id,
                    "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                    "tokens": sum(u["input_tokens"] + u["output_tokens"] for u in self.usage[-2:]),
                }
            )
        )
        return result


@lru_cache(maxsize=4)
def _bedrock_intake(graph_key: int, model_id: str, region: str, graph: GraphStore) -> Intake:
    return BedrockIntake(graph=graph, model_id=model_id, region=region)


def get_intake(settings: Annotated[Settings, Depends(get_settings)]) -> Intake:
    """FastAPI dependency. Override in tests via `app.dependency_overrides`."""
    if not settings.intake_enabled or not settings.bedrock_model_id:
        return UnavailableIntake()
    from app.graph_store import _load

    graph = _load(settings.resolved_graph_path)
    return _bedrock_intake(id(graph), settings.bedrock_model_id, settings.aws_region, graph)
