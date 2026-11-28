"""Python <-> TypeScript engine parity (docs/BUILD_PLAN.md 1.3).

Runs ``npx tsx frontend/scripts/export-traces.ts <cases> <out_dir>`` (written by Furkan in F6)
and compares its traces with the Python reference traces: the 20 fixed cases in
``tests/fixtures/parity_cases.json`` on the A4 fixture content, and the cases in
``tests/fixtures/parity_cases_v2.json`` on the real (v2) ``content/content.json``.

Pass = identical question ids, langs, correctness, top hypotheses and result fields (including
the blocking key-term ids), and every probability within 1e-9. Skips (never fails) when
Node/npx, the script or tsx is missing.
"""

import json
import math
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from engine.engine import Engine
from engine.simulate import SimulatedLearner
from engine.trace import REPO_ROOT, resolve_content_path, trace_cases

CASES_PATH = Path(__file__).parent / "fixtures" / "parity_cases.json"
CASES_V2_PATH = Path(__file__).parent / "fixtures" / "parity_cases_v2.json"
# EDURISM_FRONTEND_DIR: check parity against another checkout's frontend (e.g. a branch).
FRONTEND = Path(os.environ.get("EDURISM_FRONTEND_DIR") or REPO_ROOT / "frontend")
SCRIPT = FRONTEND / "scripts" / "export-traces.ts"
REAL_CONTENT = REPO_ROOT / "content" / "content.json"
TOL = 1e-9


def compare_traces(py: dict, ts: dict, tol: float = TOL) -> list[str]:
    """Return human-readable differences (empty list = parity)."""
    diffs: list[str] = []
    for key in ("seed", "entry_id", "think_lang", "class_lang", "learner"):
        if py.get(key) != ts.get(key):
            diffs.append(f"{key}: py={py.get(key)!r} ts={ts.get(key)!r}")
    ps, ts_steps = py["steps"], ts.get("steps", [])
    if len(ps) != len(ts_steps):
        diffs.append(f"steps: py has {len(ps)}, ts has {len(ts_steps)}")
    for a, b in zip(ps, ts_steps, strict=False):
        for key in ("i", "question_id", "lang", "correct", "top"):
            if a[key] != b.get(key):
                diffs.append(f"step {a['i']} {key}: py={a[key]!r} ts={b.get(key)!r}")
        if not isinstance(b.get("top_p"), (int, float)) or not math.isclose(
            a["top_p"], b["top_p"], rel_tol=0, abs_tol=tol
        ):
            diffs.append(f"step {a['i']} top_p: py={a['top_p']!r} ts={b.get('top_p')!r}")
        if diffs:
            break  # first divergence is what matters
    pr, tr = py["result"], ts.get("result", {})
    for key in ("outcome", "root", "language_barrier", "questions_asked", "blocking_term_ids"):
        if key in pr and pr[key] != tr.get(key):
            diffs.append(f"result.{key}: py={pr[key]!r} ts={tr.get(key)!r}")
    if not isinstance(tr.get("confidence"), (int, float)) or not math.isclose(
        pr["confidence"], tr["confidence"], rel_tol=0, abs_tol=tol
    ):
        diffs.append(f"result.confidence: py={pr['confidence']!r} ts={tr.get('confidence')!r}")
    return diffs


def _tsx_available() -> str | None:
    """Return the reason to skip, or None."""
    if shutil.which("node") is None or shutil.which("npx") is None:
        return "Node.js/npx not installed"
    if not SCRIPT.exists():
        return f"{SCRIPT.as_posix()} not written yet (Furkan, F6)"
    bin_dir = FRONTEND / "node_modules" / ".bin"
    if not ((bin_dir / "tsx").exists() or (bin_dir / "tsx.cmd").exists()):
        return "tsx not installed in frontend/ (run `npm ci` in frontend/)"
    return None


def blocking_term_ids(content: dict, case: dict) -> list[str]:
    """The Python engine's blocking key terms for a case (same run as engine.simulate)."""
    seed = int(case["seed"])
    eng = Engine(content, case["entry_id"], case["think_lang"], case["class_lang"], seed)
    learner = SimulatedLearner(
        content, case["learner"]["root"], bool(case["learner"]["lang_barrier"]), seed
    )
    while (ask := eng.next()) is not None:
        eng.answer(ask, learner.answer(ask))
    return list(eng.result().blocking_term_ids)


def _is_v2(path: Path) -> bool:
    try:
        return json.loads(path.read_text(encoding="utf-8"))["version"].startswith("2")
    except (OSError, ValueError, KeyError):
        return False


def _content_variants():
    return [
        pytest.param(CASES_PATH, id="fixture"),
        pytest.param(
            CASES_V2_PATH,
            id="real",
            marks=pytest.mark.skipif(
                not _is_v2(REAL_CONTENT), reason="content/content.json is not v2 content"
            ),
        ),
    ]


@pytest.mark.parametrize("cases_path", _content_variants())
def test_python_and_typescript_traces_match(cases_path, tmp_path):
    reason = _tsx_available()
    if reason:
        pytest.skip(f"TS parity skipped: {reason}")

    doc = json.loads(cases_path.read_text(encoding="utf-8"))
    content_path = resolve_content_path(doc)
    content = json.loads(content_path.read_text(encoding="utf-8"))
    py_traces = trace_cases(content, doc["cases"])
    # absolute content path, so a frontend from another checkout reads this content
    cases_path = tmp_path / "cases.json"
    cases_path.write_text(json.dumps({**doc, "content": str(content_path)}), encoding="utf-8")
    for case in doc["cases"]:
        py_traces[case["id"]]["result"]["blocking_term_ids"] = blocking_term_ids(content, case)

    out = tmp_path / "ts"
    proc = subprocess.run(
        [
            shutil.which("npx"),
            "--no",
            "tsx",
            "scripts/export-traces.ts",
            str(cases_path.resolve()),
            str(out.resolve()),
        ],
        cwd=FRONTEND,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert proc.returncode == 0, f"export-traces failed:\n{proc.stdout}\n{proc.stderr}"

    problems: list[str] = []
    for cid, py in py_traces.items():
        path = out / f"{cid}.json"
        if not path.exists():
            problems.append(f"{cid}: no TS trace at {path.name}")
            continue
        ts = json.loads(path.read_text(encoding="utf-8"))
        problems += [f"{cid}: {d}" for d in compare_traces(py, ts)]
    assert not problems, "parity failures:\n" + "\n".join(problems)


def test_compare_traces_detects_differences():
    doc = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    content = json.loads(resolve_content_path(doc).read_text(encoding="utf-8"))
    case = doc["cases"][0]
    py = trace_cases(content, [case])[case["id"]]
    assert compare_traces(py, json.loads(json.dumps(py))) == []
    near = json.loads(json.dumps(py))
    near["steps"][0]["top_p"] += 5e-10
    assert compare_traces(py, near) == []
    off = json.loads(json.dumps(py))
    off["steps"][0]["top_p"] += 2e-9
    assert compare_traces(py, off)
    flipped = json.loads(json.dumps(py))
    flipped["steps"][0]["correct"] = not flipped["steps"][0]["correct"]
    assert compare_traces(py, flipped)


def test_compare_traces_checks_blocking_terms():
    doc = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    content = json.loads(resolve_content_path(doc).read_text(encoding="utf-8"))
    case = doc["cases"][0]
    py = trace_cases(content, [case])[case["id"]]
    py["result"]["blocking_term_ids"] = ["area"]
    ts = json.loads(json.dumps(py))
    assert compare_traces(py, ts) == []
    ts["result"]["blocking_term_ids"] = ["length"]
    assert any("blocking_term_ids" in d for d in compare_traces(py, ts))


@pytest.mark.skipif(not _is_v2(REAL_CONTENT), reason="content/content.json is not v2 content")
def test_v2_parity_cases_match_the_real_content():
    doc = json.loads(CASES_V2_PATH.read_text(encoding="utf-8"))
    assert resolve_content_path(doc) == REAL_CONTENT.resolve()
    content = json.loads(REAL_CONTENT.read_text(encoding="utf-8"))
    entries = {e["id"] for e in content["entries"]}
    concepts = {c["id"] for c in content["concepts"]}
    cases = doc["cases"]
    assert len({c["id"] for c in cases}) == len(cases) >= 20
    assert {c["entry_id"] for c in cases} == entries
    assert {c["learner"]["root"] for c in cases} <= concepts | {"none"}
    assert {c["learner"]["lang_barrier"] for c in cases} == {True, False}
    traces = trace_cases(content, cases)
    assert {t["result"]["outcome"] for t in traces.values()} >= {"concept", "language"}
    assert any(blocking_term_ids(content, c) for c in cases)
