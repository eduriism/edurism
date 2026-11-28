"""Independent check of every answer in content/content.json (v2: curated, sourced items).

Each question and entry must:
  - have an exact expression in content/sources/verify.json (kept out of content.json) that
    evaluates, with exact fractions or sympy for equations, to the stored answer;
  - carry exactly the answer, answer_type, English text and source of its staging item in
    content/sources/questions.json (the build never changes them).
An item without a verify expression fails, so no answer goes in unchecked. The whole
content/sources/check_answers.py suite (B2) runs here too.
"""

from __future__ import annotations

import functools
import importlib.util
import json
from fractions import Fraction
from math import gcd
from pathlib import Path

import pytest

from pipeline.answer import parse_answer

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "content" / "sources"
CONTENT = json.loads((ROOT / "content" / "content.json").read_text(encoding="utf-8"))
V2 = str(CONTENT.get("version", "")).startswith("2")
pytestmark = pytest.mark.skipif(not V2, reason="content/content.json is not v2 content")


@functools.cache
def _load_checker():
    spec = importlib.util.spec_from_file_location("check_answers", SOURCES / "check_answers.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _json(name: str):
    path = SOURCES / name
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


VERIFY = _json("verify.json")
STAGED = _json("questions.json")
STAGED_ITEMS = {i["id"]: i for i in STAGED.get("questions", []) + STAGED.get("entries", [])}
ITEMS = {i["id"]: i for i in CONTENT["questions"] + CONTENT["entries"]}


def _evaluate(expr: str) -> Fraction:
    namespace = {
        "Fraction": Fraction,
        "gcd": gcd,
        "solve": _load_checker().solve,
        "__builtins__": {"len": len, "range": range, "sum": sum, "min": min},
    }
    return Fraction(eval(expr, namespace))  # noqa: S307 - trusted, repo-local verify expressions


@pytest.mark.parametrize("item_id", sorted(ITEMS))
def test_answer_matches_the_independent_computation(item_id):
    assert item_id in VERIFY, f"add a verify expression for {item_id} to content/sources"
    assert parse_answer(ITEMS[item_id]["answer"]) == _evaluate(VERIFY[item_id])


@pytest.mark.parametrize("item_id", sorted(ITEMS))
def test_answer_text_and_source_are_the_staged_ones(item_id):
    item, staged = ITEMS[item_id], STAGED_ITEMS[item_id]
    assert item["answer"] == str(staged["answer"])
    assert item["answer_type"] == staged["answer_type"]
    assert item["source"] == staged["source"]
    assert item["text"]["en"] == staged["text_en"]


def test_source_checks_pass():
    assert _load_checker().check() == []
