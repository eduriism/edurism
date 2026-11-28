import json
from fractions import Fraction
from pathlib import Path

import pytest

from pipeline.answer import answers_equal, parse_answer

CASES = json.loads(
    (Path(__file__).parent / "fixtures" / "answers.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("case", CASES["accept"], ids=lambda c: repr(c["input"]))
def test_accepts(case):
    assert parse_answer(case["input"]) == Fraction(case["num"], case["den"])


@pytest.mark.parametrize("text", CASES["reject"], ids=repr)
def test_rejects(text):
    assert parse_answer(text) is None


def test_fixture_values_are_reduced():
    for case in CASES["accept"]:
        f = Fraction(case["num"], case["den"])
        assert (f.numerator, f.denominator) == (case["num"], case["den"]), case


def test_equal_forms():
    for a in ["0,5", "0.5", "1/2", "2/4", " 1 / 2 "]:
        assert answers_equal(a, "1/2")
    assert not answers_equal("2/7", "7/12")
    assert not answers_equal("abc", "abc")


def test_non_string_is_none():
    assert parse_answer(None) is None  # type: ignore[arg-type]
    assert parse_answer(5) is None  # type: ignore[arg-type]


CONTENT = json.loads(
    (Path(__file__).resolve().parents[2] / "content" / "content.json").read_text(encoding="utf-8")
)


def _content_answers() -> list[str]:
    out = [q["answer"] for q in CONTENT["questions"]]
    out += [m["answer"] for q in CONTENT["questions"] for m in q.get("mistakes", [])]
    out += [e[k] for e in CONTENT["entries"] for k in ("answer", "attempt") if k in e]
    return out


@pytest.mark.parametrize("answer", sorted(set(_content_answers())))
def test_every_shipped_answer_still_parses_to_itself(answer):
    # Typing the canonical answer exactly as stored must always be read as that number.
    assert parse_answer(answer) == Fraction(answer)
