"""POST /intake: placement in the concept graph, every model id checked in code."""

from __future__ import annotations

import json
import logging
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.graph_store import GraphStore
from app.intake import (
    BedrockIntake,
    IntakeThrottled,
    UnavailableIntake,
    area_prompt,
    get_intake,
    placement_from,
)
from pipeline.bedrock import StubBedrockClient, client_error


def graph() -> GraphStore:
    def c(cid: str, area: str, prereqs: list[str], n: int, level: str = "school") -> dict:
        return {
            "id": cid,
            "level": level,
            "area": area,
            "layer": 0,
            "prereqs": prereqs,
            "name": {"en": cid.replace("_", " ")},
            "statement": {"en": f"About {cid}."},
            "translation_status": {"en": "human"},
            "source_id": "s",
            "questions": n,
        }

    return GraphStore(
        {
            "version": "3.0",
            "min_questions": 2,
            "areas": [
                {"id": "nf", "level": "school", "title": {"en": "Fractions"}},
                {"id": "calc", "level": "university", "title": {"en": "Calculus"}},
                {"id": "empty", "level": "school", "title": {"en": "Nothing here"}},
            ],
            "concepts": [
                c("equiv", "nf", [], 3),
                c("common_den", "nf", ["equiv"], 3),
                c("add_frac", "nf", ["common_den"], 4),
                c("mixed", "nf", ["add_frac"], 0),
                c("chain_rule", "calc", ["add_frac"], 3, "university"),
            ],
        }
    )


def stub(*replies: Any) -> StubBedrockClient:
    queue = list(replies)
    return StubBedrockClient(lambda request: queue.pop(0))


@pytest.fixture
def intake_app(app: FastAPI) -> FastAPI:
    return app


def use(app: FastAPI, client: StubBedrockClient) -> BedrockIntake:
    service = BedrockIntake(
        graph=graph(), model_id="eu.anthropic.claude-haiku-5-5", region="eu-west-1", client=client
    )
    app.dependency_overrides[get_intake] = lambda: service
    return service


def post(client: TestClient, **body: Any):
    return client.post("/intake", json={"text": "What is 2/3 + 1/4? I got 3/7", **body})


def test_places_a_problem_and_keeps_only_valid_suspects(app: FastAPI, client: TestClient):
    bedrock = stub(
        {"kind": "math", "area_ids": ["nf", "made_up"]},
        {
            "concept_id": "add_frac",
            "alternatives": ["common_den", "chain_rule", "add_frac"],
            "suspects": ["common_den", "chain_rule", "nope", "equiv"],
            "confidence": "high",
        },
    )
    use(app, bedrock)
    resp = post(client, answer="3/7")
    assert resp.status_code == 200
    assert resp.json() == {
        "status": "ok",
        "concept_id": "add_frac",
        "area_id": "nf",
        "level": "school",
        "confidence": "high",
        "suspects": ["common_den", "equiv"],
        "alternatives": ["common_den"],
    }
    # Stage 2 only saw the chosen area's concepts; the learner's answer reached the model.
    prompt = bedrock.calls[1]["messages"][0]["content"][0]["text"]
    assert "add_frac" in prompt and "- chain_rule:" not in prompt
    assert "3/7" in prompt


def test_not_covered_when_the_concept_has_no_questions(app: FastAPI, client: TestClient):
    use(
        app,
        stub(
            {"kind": "math", "area_ids": ["nf"]},
            {
                "concept_id": "mixed",
                "alternatives": ["add_frac"],
                "suspects": ["equiv"],
                "confidence": "medium",
            },
        ),
    )
    body = post(client).json()
    assert body["status"] == "not_covered"
    assert body["concept_id"] == "mixed"
    assert body["suspects"] == [] and body["alternatives"] == ["add_frac"]


@pytest.mark.parametrize("kind,status", [("not_math", "not_math"), ("too_vague", "too_vague")])
def test_not_math_and_too_vague_skip_the_second_call(app, client, kind, status):
    bedrock = stub({"kind": kind, "area_ids": []})
    use(app, bedrock)
    assert post(client).json()["status"] == status
    assert len(bedrock.calls) == 1


def test_an_unknown_concept_id_falls_back_to_an_alternative_or_too_vague():
    g = graph()
    p = placement_from(g, ["nf"], {"concept_id": "x", "alternatives": ["equiv"], "suspects": []})
    assert p.status == "ok" and p.concept_id == "equiv"
    p = placement_from(g, ["nf"], {"concept_id": "chain_rule", "alternatives": [], "suspects": []})
    assert p.status == "too_vague"  # not in the areas the first call picked


def test_areas_without_concepts_are_not_offered():
    assert "Nothing here" not in area_prompt(graph(), "x", None, None)


def test_throttling_is_429_and_other_failures_503(app: FastAPI, client: TestClient):
    use(app, stub(*[client_error("ThrottlingException", 429)] * 5))
    assert post(client).status_code == 429
    use(app, stub(*[client_error("AccessDeniedException", 403)] * 5))
    assert post(client).status_code == 503


def test_unavailable_without_bedrock(app: FastAPI, client: TestClient):
    app.dependency_overrides[get_intake] = lambda: UnavailableIntake()
    assert post(client).status_code == 503


def test_bad_requests_are_400(app: FastAPI, client: TestClient):
    use(app, stub())
    assert client.post("/intake", json={"text": ""}).status_code == 400
    assert client.post("/intake", json={"text": "x" * 2001}).status_code == 400
    assert client.post("/intake", json={"text": "abc", "level": "phd"}).status_code == 400
    assert client.post("/intake", json={"text": "abc", "extra": 1}).status_code == 400


def test_the_learner_text_is_never_logged(app, client, caplog, capsys):
    secret = "My name is Ada and I failed 2/3 + 1/4"
    use(
        app,
        stub(
            {"kind": "math", "area_ids": ["nf"]},
            {"concept_id": "add_frac", "alternatives": [], "suspects": [], "confidence": "low"},
        ),
    )
    with caplog.at_level(logging.DEBUG):
        assert client.post("/intake", json={"text": secret}).status_code == 200
    out = capsys.readouterr()
    assert "Ada" not in caplog.text + out.out + out.err
    events = [json.loads(r.getMessage()) for r in caplog.records if r.name == "edurism.intake"]
    assert events and events[0]["status"] == "ok"


def test_throttled_error_class_maps_to_429():
    assert IntakeThrottled.status_code == 429
