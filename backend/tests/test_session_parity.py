"""v3 session packs: Python (engine/session.py) and TypeScript (src/content/session.ts) build the
same pack, and the engine (with intake's prior) gives the same trace on it.

Runs on the real content/graph.json + content/bank when present (skipped otherwise), plus unit
checks on a tiny graph. The TS half skips (never fails) when Node/npx or tsx is missing.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from engine.engine import Engine
from engine.session import (
    SUSPECT_WEIGHT,
    entry_id_for,
    prior_for,
    select_concepts,
    session_content,
    session_prereqs,
)
from engine.simulate import SimulatedLearner, run_diagnosis
from engine.trace import REPO_ROOT
from tests.test_parity import FRONTEND, _tsx_available, compare_traces

CONTENT_DIR = REPO_ROOT / "content"
GRAPH = CONTENT_DIR / "graph.json"
SCRIPT = FRONTEND / "scripts" / "export-sessions.ts"


def tiny_graph() -> dict:
    """a <- b <- c <- d, plus x (uncovered) between b and e: e builds on x builds on a."""

    def c(cid: str, prereqs: list[str], n: int) -> dict:
        return {
            "id": cid,
            "prereqs": prereqs,
            "questions": n,
            "name": {"en": cid},
            "statement": {"en": cid},
            "translation_status": {"en": "human"},
            "source_id": "s",
            "level": "school",
            "area": "ar",
            "layer": 0,
        }

    return {
        "version": "3.0",
        "min_questions": 2,
        "sources": [{"id": "s", "name": "S", "license": "CC BY 4.0", "attribution": "S"}],
        "concepts": [
            c("a", [], 2),
            c("b", ["a"], 2),
            c("x", ["a"], 0),
            c("e", ["x"], 3),
            c("d", ["b", "e"], 3),
        ],
    }


def tiny_bank(graph: dict) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for c in graph["concepts"]:
        out[c["id"]] = [
            {
                "id": f"{c['id']}_{i}",
                "concept": c["id"],
                "answer": str(i),
                "answer_type": "integer",
                "text": {"en": f"q {i}"},
                "key_terms": [],
                "translation_status": {"en": "human"},
                "source_id": "s",
            }
            for i in range(c["questions"])
        ]
    return out


def test_selection_skips_uncovered_concepts_but_walks_through_them():
    g = tiny_graph()
    assert select_concepts(g, "d") == ["d", "b", "e", "a"]
    prereqs = session_prereqs(g, ["d", "b", "e", "a"])
    assert prereqs["e"] == ["a"]  # through the uncovered x
    assert select_concepts(g, "x") == []


def test_selection_respects_the_cap_with_hubs_first():
    g = tiny_graph()
    # Room for one more after d: b and e are at distance 1, equally connected -> discovery order.
    assert select_concepts(g, "d", max_concepts=2) == ["d", "b"]


def test_session_pack_has_one_entry_and_excludes_its_question():
    g = tiny_graph()
    s = session_content(g, tiny_bank(g), "d", seed=1, class_lang="de")
    assert s is not None
    entry = s["entries"][0]
    assert entry["id"] == entry_id_for("d_1") and entry["class_language"] == "de"
    assert "d_1" not in {q["id"] for q in s["questions"]}
    assert [c["id"] for c in s["concepts"]] == ["a", "b", "e", "d"]
    assert [c["layer"] for c in s["concepts"]] == [0, 1, 1, 2]
    assert s["concepts"][0]["source"] == {"name": "S", "license": "CC BY 4.0"}


def test_prior_raises_the_suspects_and_uniform_prior_is_unchanged():
    g = tiny_graph()
    s = session_content(g, tiny_bank(g), "d", seed=1, class_lang="en")
    assert s is not None
    entry = s["entries"][0]["id"]
    assert prior_for(["zzz"], s) is None
    prior = prior_for(["b", "zzz"], s)
    assert prior == {"b": SUSPECT_WEIGHT}
    plain = Engine(s, entry, "en", "en", 7).posterior()
    ones = Engine(s, entry, "en", "en", 7, prior={}).posterior()
    assert plain == ones  # all weights 1 -> exactly the uniform prior
    weighted = Engine(s, entry, "en", "en", 7, prior=prior).posterior()
    assert weighted["b|0"] == pytest.approx(3 * weighted["a|0"])


def _real_cases() -> list[dict]:
    graph = json.loads(GRAPH.read_text(encoding="utf-8"))
    by_id = {c["id"]: c for c in graph["concepts"]}
    starts = [
        "ccss_8_ee_c_7_b",
        "ccss_3_md_c_7_b",
        "ccss_5_nf_a_1",
        "ccss_hss_cp_a_3",
        "uni_calculus_1__chain_rule",
        "uni_linear_algebra__eigenvalues_eigenvectors",
    ]
    cases: list[dict] = []
    for n, start in enumerate(s for s in starts if s in by_id):
        sel = select_concepts(graph, start)
        if not sel:
            continue
        for k, (think, cls, barrier) in enumerate(
            [("en", "de", False), ("tr", "de", True), ("de", "de", False)]
        ):
            root = sel[min(len(sel) - 1, 1 + k)]
            cases.append(
                {
                    "id": f"s{n}_{k}",
                    "start": start,
                    "seed": 2026 + 17 * n + k,
                    "think_lang": think,
                    "class_lang": cls,
                    "suspects": sel[1:3] if k != 2 else [],
                    "learner": {"root": root, "lang_barrier": barrier},
                }
            )
    return cases


@pytest.mark.skipif(not GRAPH.exists(), reason="content/graph.json not built")
def test_python_and_typescript_sessions_match(tmp_path: Path):
    reason = _tsx_available()
    if reason or not SCRIPT.exists():
        pytest.skip(f"TS session parity skipped: {reason or 'no export-sessions.ts'}")
    graph = json.loads(GRAPH.read_text(encoding="utf-8"))
    cases = _real_cases()
    assert len(cases) >= 12
    bank: dict[str, list[dict]] = {}
    for case in cases:
        for cid in select_concepts(graph, case["start"]):
            if cid not in bank:
                path = CONTENT_DIR / "bank" / f"{cid}.json"
                bank[cid] = json.loads(path.read_text(encoding="utf-8"))["questions"]
    cases_path = tmp_path / "cases.json"
    cases_path.write_text(json.dumps(cases), encoding="utf-8")
    out = tmp_path / "ts"
    proc = subprocess.run(
        [
            shutil.which("npx"),
            "--no",
            "tsx",
            "scripts/export-sessions.ts",
            str(cases_path),
            str(out),
            str(CONTENT_DIR),
        ],
        cwd=FRONTEND,
        capture_output=True,
        text=True,
        timeout=300,
    )
    assert proc.returncode == 0, f"export-sessions failed:\n{proc.stdout}\n{proc.stderr}"
    problems: list[str] = []
    for case in cases:
        py_session = session_content(
            graph, bank, case["start"], seed=case["seed"], class_lang=case["class_lang"]
        )
        ts_session = json.loads((out / f"{case['id']}.session.json").read_text(encoding="utf-8"))
        if py_session != ts_session:
            problems.append(f"{case['id']}: session packs differ")
            continue
        assert py_session is not None
        entry = py_session["entries"][0]["id"]
        run_case = {**case, "entry_id": entry}
        prior = prior_for(case["suspects"], py_session)
        if prior:
            run_case["prior"] = prior
        py = run_diagnosis(py_session, run_case)
        eng = Engine(
            py_session, entry, case["think_lang"], case["class_lang"], case["seed"], prior=prior
        )
        learner = SimulatedLearner(
            py_session, case["learner"]["root"], case["learner"]["lang_barrier"], case["seed"]
        )
        while (ask := eng.next()) is not None:
            eng.answer(ask, learner.answer(ask))
        py["result"]["blocking_term_ids"] = eng.result().blocking_term_ids
        ts = json.loads((out / f"{case['id']}.json").read_text(encoding="utf-8"))
        problems += [f"{case['id']}: {d}" for d in compare_traces(py, ts)]
    assert not problems, "\n".join(problems)
