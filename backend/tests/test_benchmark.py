"""Engine benchmark smoke tests (small n, fast)."""

import json
from pathlib import Path

from benchmark.benchmark import main, run_benchmark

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
