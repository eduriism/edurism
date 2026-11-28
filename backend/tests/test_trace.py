"""Trace CLI + golden traces (Python-only regression guard; TS parity is tests/test_parity.py)."""

import json
import math
from pathlib import Path

import pytest

from engine.trace import REPO_ROOT, main, resolve_content_path, trace_cases

FIXTURES = Path(__file__).parent / "fixtures"
CASES_PATH = FIXTURES / "parity_cases.json"
GOLDEN_DIR = FIXTURES / "engine_golden"
GOLDEN_IDS = sorted(p.stem for p in GOLDEN_DIR.glob("*.json"))
REGEN = (
    "regenerate deliberately with: python -m engine.trace tests/fixtures/parity_cases.json <tmp> "
    "and copy the golden ids into tests/fixtures/engine_golden/"
)


def _cases_doc():
    return json.loads(CASES_PATH.read_text(encoding="utf-8"))


def test_parity_cases_file_shape():
    doc = _cases_doc()
    cases = doc["cases"]
    assert len(cases) == 20
    assert len({c["id"] for c in cases}) == 20
    assert {c["entry_id"] for c in cases} == {"entry_derivative", "entry_rectangle"}
    assert any(c["learner"]["root"] == "none" for c in cases)
    assert {c["learner"]["lang_barrier"] for c in cases} == {True, False}
    assert any(c["think_lang"] == c["class_lang"] for c in cases)
    assert resolve_content_path(doc) == (REPO_ROOT / doc["content"]).resolve()
    assert resolve_content_path(doc).exists()


def test_cli_writes_one_trace_per_case(tmp_path):
    assert main([str(CASES_PATH), str(tmp_path)]) == 0
    files = sorted(tmp_path.glob("*.json"))
    assert [f.stem for f in files] == sorted(c["id"] for c in _cases_doc()["cases"])
    t = json.loads(files[0].read_text(encoding="utf-8"))
    assert set(t) == {"seed", "entry_id", "think_lang", "class_lang", "learner", "steps", "result"}


def _assert_trace_equal(got, want, tol):
    assert {k: v for k, v in got.items() if k not in ("steps", "result")} == {
        k: v for k, v in want.items() if k not in ("steps", "result")
    }
    assert len(got["steps"]) == len(want["steps"])
    for g, w in zip(got["steps"], want["steps"], strict=True):
        assert {k: g[k] for k in ("i", "question_id", "lang", "correct", "top")} == {
            k: w[k] for k in ("i", "question_id", "lang", "correct", "top")
        }
        assert math.isclose(g["top_p"], w["top_p"], rel_tol=0, abs_tol=tol)
    gr, wr = got["result"], want["result"]
    assert {k: gr[k] for k in gr if k != "confidence"} == {
        k: wr[k] for k in wr if k != "confidence"
    }
    assert math.isclose(gr["confidence"], wr["confidence"], rel_tol=0, abs_tol=tol)


def test_golden_files_exist():
    assert len(GOLDEN_IDS) >= 4


@pytest.mark.parametrize("case_id", GOLDEN_IDS)
def test_golden_traces_unchanged(case_id):
    doc = _cases_doc()
    content = json.loads(resolve_content_path(doc).read_text(encoding="utf-8"))
    case = next(c for c in doc["cases"] if c["id"] == case_id)
    got = trace_cases(content, [case])[case_id]
    want = json.loads((GOLDEN_DIR / f"{case_id}.json").read_text(encoding="utf-8"))
    try:
        _assert_trace_equal(got, want, 1e-12)
    except AssertionError as e:
        raise AssertionError(f"golden trace {case_id} changed; {REGEN}") from e
