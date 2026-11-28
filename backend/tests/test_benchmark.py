"""Engine benchmark smoke tests (small n, fast)."""

import json
from pathlib import Path

from benchmark.benchmark import main, run_benchmark, sample_learners

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "engine_content.json"
FIXTURE = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_benchmark_is_deterministic_and_well_formed():
    a = run_benchmark(FIXTURE, n=30, seed=3)
    assert a == run_benchmark(FIXTURE, n=30, seed=3)
    o = a["overall"]
    assert o["n"] == 30
    assert sum(o["outcomes"].values()) == 30
    assert 0 <= o["accuracy"]["both"] <= min(o["accuracy"]["root"], o["accuracy"]["lang"]) <= 1
    assert 1 <= o["questions_asked"]["max"] <= 12
    assert set(a["by_entry"]) == {"entry_derivative", "entry_rectangle"}
    assert run_benchmark(FIXTURE, n=30, seed=4) != a


def test_benchmark_cli_writes_json(tmp_path):
    out = tmp_path / "engine.json"
    assert (
        main(["--content", str(FIXTURE_PATH), "--n", "10", "--seed", "1", "--out", str(out)]) == 0
    )
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["content_version"] == "1.0"
    assert data["params"]["n"] == 10 and data["params"]["seed"] == 1
    assert data["overall"]["n"] == 10


def test_committed_fixture_results_are_labelled():
    path = Path(__file__).resolve().parents[1] / "benchmark" / "results" / "engine_fixture.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["label"].startswith("FIXTURE-BASED")
    assert data["content_path"].endswith("tests/fixtures/engine_content.json")


def test_refactored_sampling_reproduces_committed_fixture_results():
    """sample_learners/score_engine (shared with the LLM baseline) change no draw: the committed
    n=500 fixture results, made before the refactor, are reproduced exactly."""
    path = Path(__file__).resolve().parents[1] / "benchmark" / "results" / "engine_fixture.json"
    committed = json.loads(path.read_text(encoding="utf-8"))
    got = run_benchmark(FIXTURE, n=committed["params"]["n"], seed=committed["params"]["seed"])
    for key in ("params", "overall", "by_entry"):
        assert got[key] == committed[key], key


def test_sample_learners_is_a_deterministic_prefix():
    a = list(sample_learners(FIXTURE, 40, seed=7))
    assert a == list(sample_learners(FIXTURE, 40, seed=7))
    assert a[:10] == list(sample_learners(FIXTURE, 10, seed=7))
    assert [c.index for c in a] == list(range(40))
    assert [c.entry_id for c in a[:4]] == ["entry_derivative", "entry_rectangle"] * 2
    assert all(0 <= c.seed < 2**31 for c in a)
    assert {c.think_lang for c in a} == {"en"} and {c.class_lang for c in a} == {"de"}
    assert a != list(sample_learners(FIXTURE, 40, seed=8))
