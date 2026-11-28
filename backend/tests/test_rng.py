import json
from pathlib import Path

from engine.rng import mulberry32

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "rng_42.json").read_text(encoding="utf-8")
)


def test_mulberry32_seed_42_matches_fixture():
    rng = mulberry32(FIXTURE["seed"])
    assert [rng() for _ in FIXTURE["values"]] == FIXTURE["values"]


def test_same_seed_same_sequence_and_range():
    a, b = mulberry32(2026), mulberry32(2026)
    values = [a() for _ in range(1000)]
    assert values == [b() for _ in range(1000)]
    assert all(0.0 <= v < 1.0 for v in values)


def test_different_seeds_differ():
    assert mulberry32(1)() != mulberry32(2)()
