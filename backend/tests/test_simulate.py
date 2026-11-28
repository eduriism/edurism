"""Simulated learner and run_diagnosis (docs/BUILD_PLAN.md 1.3)."""

import json
from pathlib import Path

from engine.engine import Ask
from engine.rng import mulberry32
from engine.simulate import LEARNER_SEED_OFFSET, SimulatedLearner, run_diagnosis

FIXTURE = json.loads(
    (Path(__file__).parent / "fixtures" / "engine_content.json").read_text(encoding="utf-8")
)

CASE = {
    "id": "x",
    "seed": 2026,
    "entry_id": "entry_derivative",
    "think_lang": "en",
    "class_lang": "de",
    "learner": {"root": "frac_add", "lang_barrier": True},
}


def test_learner_probabilities_follow_likelihood_table():
    lr = SimulatedLearner(FIXTURE, "frac_add", True, 1)
    assert lr.p_correct(Ask("alg_frac_1", "class")) == 0.08  # depends on frac_add
    assert lr.p_correct(Ask("alg_frac_1", "think")) == 0.08
    assert lr.p_correct(Ask("frac_equiv_1", "class")) == 0.30  # mastered, barrier
    assert lr.p_correct(Ask("frac_equiv_1", "think")) == 0.9
    lr = SimulatedLearner(FIXTURE, "none", False, 1)
    assert lr.p_correct(Ask("deriv_quotient_1", "class")) == 0.9


def test_learner_rng_is_seed_plus_offset_one_draw_per_answer():
    lr = SimulatedLearner(FIXTURE, "none", True, 77)
    ref = mulberry32(77 + LEARNER_SEED_OFFSET)
    asks = [Ask("frac_equiv_1", "class"), Ask("frac_equiv_1", "think"), Ask("int_mul_1", "class")]
    for a in asks:
        assert lr.answer(a) == (ref() < lr.p_correct(a))


def test_trace_format_matches_spec():
    t = run_diagnosis(FIXTURE, CASE)
    assert list(t) == ["seed", "entry_id", "think_lang", "class_lang", "learner", "steps", "result"]
    assert t["learner"] == {"root": "frac_add", "lang_barrier": True}
    assert list(t["result"]) == [
        "outcome",
        "root",
        "language_barrier",
        "confidence",
        "questions_asked",
    ]
    for i, s in enumerate(t["steps"]):
        assert list(s) == ["i", "question_id", "lang", "correct", "top", "top_p"]
        assert s["i"] == i and s["lang"] in ("class", "think")
        assert isinstance(s["correct"], bool) and 0 < s["top_p"] <= 1
    assert t["result"]["questions_asked"] == len(t["steps"])
    assert t["steps"][-1]["top_p"] == t["result"]["confidence"]
    json.dumps(t)  # serialisable
