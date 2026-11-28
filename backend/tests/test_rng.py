import json
import shutil
import subprocess
from pathlib import Path

import pytest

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


JS_MULBERRY32 = """
function mulberry32(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const seeds = JSON.parse(process.argv[1]);
const out = {};
for (const s of seeds) { const r = mulberry32(s); out[s] = Array.from({length: 200}, () => r()); }
process.stdout.write(JSON.stringify(out));
"""

NODE_SEEDS = [0, 1, 42, 2026, 2026 + 1000003, 4294967295, 4294967295 + 1000003]


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js not installed")
def test_mulberry32_bit_exact_against_node():
    """Runs the BUILD_PLAN 1.3 TypeScript mulberry32 (as plain JS) and compares bit-exactly.

    Includes seeds >= 2**32 (learner seed = seed + 1000003): both sides reduce mod 2**32.
    """
    proc = subprocess.run(
        [shutil.which("node"), "-e", JS_MULBERRY32, json.dumps(NODE_SEEDS)],
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )
    js = json.loads(proc.stdout)
    for s in NODE_SEEDS:
        r = mulberry32(s)
        assert [r() for _ in range(200)] == js[str(s)], f"seed {s}"
