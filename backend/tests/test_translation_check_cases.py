"""The shared translation check cases run through both callers, so the Lambda and the pipeline
can't drift apart (fixtures/translation_check_cases.json)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from app.text_checks import translation_problems
from pipeline.translate_content import Job, check_translation

CASES: list[dict[str, Any]] = json.loads(
    (Path(__file__).parent / "fixtures" / "translation_check_cases.json").read_text(
        encoding="utf-8"
    )
)["cases"]
ANSWER_LEAK = "contains the answer"


def assert_matches(problems: list[str], expect: list[str]) -> None:
    """One problem per expected fragment, each fragment found in a different problem."""
    assert len(problems) == len(expect), problems
    remaining = list(problems)
    for fragment in expect:
        hit = next((p for p in remaining if fragment in p), None)
        assert hit is not None, (fragment, problems)
        remaining.remove(hit)


def live(case: dict[str, Any]) -> list[str]:
    return translation_problems(
        case["source_text"],
        case["source_terms"],
        case["lang"],
        case["text"],
        case["term_ids"],
        case["terms"],
        answer=case.get("answer"),
    )


def pipeline(case: dict[str, Any]) -> list[str]:
    job = Job(
        "q_g1",
        "generated",
        case["source_text"],
        case["source_terms"],
        case.get("answer", ""),
        [case["lang"]],
    )
    tr = {"lang": case["lang"], "text": case["text"], "key_terms": case["terms"]}
    raw_terms = [{"id": tid, "text": case["terms"].get(tid, "")} for tid in case["term_ids"]]
    return check_translation(job, case["lang"], tr, raw_terms)


def test_cases_are_unique_and_cover_accept_and_reject() -> None:
    names = [c["name"] for c in CASES]
    assert len(names) == len(set(names))
    assert any(not c["expect"] for c in CASES)
    assert any(ANSWER_LEAK in c["expect"] for c in CASES)


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_live_checks(case: dict[str, Any]) -> None:
    assert_matches(live(case), case["expect"])


@pytest.mark.parametrize("case", CASES, ids=[c["name"] for c in CASES])
def test_pipeline_checks(case: dict[str, Any]) -> None:
    # The pipeline never lets the model write the answer, so it doesn't pass it to the check.
    assert_matches(pipeline(case), [f for f in case["expect"] if f != ANSWER_LEAK])
    assert pipeline(case) == translation_problems(
        case["source_text"],
        case["source_terms"],
        case["lang"],
        case["text"],
        case["term_ids"],
        case["terms"],
    )
